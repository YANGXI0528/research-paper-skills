"""生图模型出图（路线 A）：只用于幻灯片、汇报封面等展示性材料的概念图与场景图。

论文、学位论文、技术报告正文中的图不用本脚本；数据、结果、机理与需要精确结构的图用代码路线（B、C、D、E）。

用法：
    python imagegen.py status                                   # 接口是否已配置（不显示密钥）
    python imagegen.py make --prompt-file 描述.txt --out figs/gen/<标签> [--ratio 16:9] [--n 3]
                            [--style-file 风格.txt] [--ref 参考图.png ...] [--model 模型名] [--allow-text] [--transparent]
                                                                # 出 n 张候选，写出记录 <out>/record.json

接口尚未配置时，make 把拼好的提示词写到 <out>/prompt.txt 并以返回码 2 退出：把这段提示词交给用户，
由用户在自选的模型中出图，再把图放回 <out>/。

密钥与接口地址（不进仓库、不进命令行、不进记录）：
    只从环境变量或本机配置文件读取。
    环境变量：FIGGEN_PROVIDER、FIGGEN_API_KEY、FIGGEN_MODEL、FIGGEN_BASE_URL（后两项按服务商需要）。
    配置文件：~/.claude/secrets/imagegen.json（可用 FIGGEN_CONFIG 改路径），内容形如
        {"provider": "openai-images", "api_key": "...", "model": "...", "base_url": "https://..."}
    已有适配函数：openai-images（OpenAI 图像接口格式，官方接口与兼容它的中转服务通用）。
    配置文件放在技能仓库目录之内时脚本拒绝读取。记录文件只写服务商名与模型名，不写密钥和地址。

提示词：英文书写，只描述画面；图中不带任何文字（标签放进页面后用文本框叠加）；
不写未发表的方法细节、单位与人员名称、甲方信息。脚本检出中文时停止，--allow-text 可放行。
"""
import argparse
import base64
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SKILLS_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = Path.home() / '.claude' / 'secrets' / 'imagegen.json'
RATIOS = {'16:9', '4:3', '3:2', '1:1', '21:9', '3:4', '9:16'}
NO_TEXT = ('No text of any kind in the image: no letters, numbers, labels, captions, logos or watermarks. '
           'Leave clean areas where labels can be overlaid later.')
BASE = 'Pure white or very light background. Clean, uncluttered composition with one clear main subject.'
TRANSPARENT = 'Fully transparent background: the subject is isolated with clean edges, no floor, no backdrop. One clear main subject.'

# ---------------- 服务商适配 ----------------
# 每个适配函数的签名：
#     fn(cfg: dict, prompt: str, ratio: str, n: int, refs: list[Path]) -> list[bytes]   # 每张图的 PNG 或 JPEG 字节
# cfg 含 provider、api_key、model、base_url。函数内不打印 cfg，不把请求头写入异常信息。
# 用户提供接口后，在这里加一个函数并登记到 PROVIDERS；先读该服务商的官方文档，确认
# 宽高比、参考图输入、返回格式（URL 或 base64）的写法，再用一条无敏感内容的提示词实测。
PROVIDERS = {}


def provider(name):
    def deco(fn):
        PROVIDERS[name] = fn
        return fn
    return deco


# OpenAI 图像接口格式（官方接口与兼容它的中转服务通用）：
#   无参考图：POST {base_url}/v1/images/generations，JSON；有参考图：POST {base_url}/v1/images/edits，multipart。
#   尺寸用 size（宽x高，两边为 16 的倍数），没有单独的宽高比参数；返回 data[].b64_json 或 data[].url。
OPENAI_SIZES = {'16:9': '2048x1152', '4:3': '1536x1152', '3:2': '1536x1024', '1:1': '1024x1024',
                '21:9': '2352x1008', '3:4': '1152x1536', '9:16': '1152x2048'}


def _http(url, data, headers, timeout=600):
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, data=data, headers=headers, method='POST' if data is not None else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:  # 只带状态码与响应正文开头，不带请求头
        body = e.read()[:400].decode('utf-8', 'replace')
        raise RuntimeError(f'HTTP {e.code}：{body}') from None


def _http_retry(url, data, headers, tries=3, wait=20):
    """上游繁忙（429）或服务端错误（5xx）时等一会儿重试；其余错误直接抛出。"""
    import time
    for k in range(tries):
        try:
            return _http(url, data, headers)
        except RuntimeError as e:
            if k == tries - 1 or not re.match(r'HTTP (429|5\d\d)', str(e)):
                raise
            print(f'接口繁忙，{wait} 秒后重试（第 {k + 2} 次）', file=sys.stderr)
            time.sleep(wait)


def _multipart(fields, files):
    import uuid
    bd = uuid.uuid4().hex
    out = []
    for k, v in fields:
        out.append(f'--{bd}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode('utf-8'))
    for k, path in files:
        mime = 'image/png' if path.suffix.lower() == '.png' else 'image/jpeg'
        out.append(f'--{bd}\r\nContent-Disposition: form-data; name="{k}"; filename="ref{path.suffix.lower()}"\r\n'
                   f'Content-Type: {mime}\r\n\r\n'.encode('utf-8') + path.read_bytes() + b'\r\n')
    out.append(f'--{bd}--\r\n'.encode('utf-8'))
    return b''.join(out), f'multipart/form-data; boundary={bd}'


def _image_bytes(item):
    """兼容 base64、data URI 与下载地址；无效条目不计为候选。"""
    if not isinstance(item, dict):
        return None
    b64, url = item.get('b64_json'), item.get('url')
    b64 = b64.strip() if isinstance(b64, str) else ''
    if re.match(r'https?://', b64):  # 有的中转服务把地址放在 b64_json 里
        b64, url = '', b64
    if b64:
        encoded = ''.join(b64.rsplit('base64,', 1)[-1].split())
        try:
            blob = base64.b64decode(encoded + '=' * (-len(encoded) % 4), validate=True)
        except ValueError:
            return None
    elif isinstance(url, str) and re.match(r'https?://', url.strip()):
        blob = _http(url.strip(), None, {'User-Agent': 'python-urllib'})  # 下载图片不带密钥
    else:
        return None
    return blob if blob.startswith((b'\x89PNG\r\n\x1a\n', b'\xff\xd8\xff')) else None


@provider('openai-images')
def openai_images(cfg, prompt, ratio, n, refs):
    base = (cfg.get('base_url') or '').strip().rstrip('/')
    if not base:
        raise RuntimeError('配置中缺 base_url（接口地址）')
    if not cfg.get('model'):
        raise RuntimeError('配置中缺 model（模型名）')
    if not re.match(r'https?://', base):
        base = 'https://' + base
    base = re.sub(r'/v1$', '', base)
    auth = {'Authorization': 'Bearer ' + cfg['api_key']}
    size = OPENAI_SIZES[ratio]
    images = []
    for _ in range(n):  # 接口可能一次少于 n 张，按缺额补请求，最多 n 次
        need = n - len(images)
        if need <= 0:
            break
        fields = {'model': cfg['model'], 'prompt': prompt, 'size': size, 'n': need, 'response_format': 'b64_json'}
        if cfg.get('background'):
            fields.update(background=cfg['background'], output_format='png')
        if refs:
            data, ctype = _multipart(fields.items(), [('image', r) for r in refs])
            endpoint = 'edits'
        else:
            data, ctype = json.dumps(fields).encode('utf-8'), 'application/json'
            endpoint = 'generations'
        raw = _http_retry(f'{base}/v1/images/{endpoint}', data, {**auth, 'Content-Type': ctype})
        try:
            result = json.loads(raw)
        except ValueError:
            raise RuntimeError('接口响应为空或不是有效的 JSON') from None
        items = result.get('data') if isinstance(result, dict) else None
        before = len(images)
        for item in items if isinstance(items, list) else []:
            blob = _image_bytes(item)
            if blob is not None:
                images.append(blob)
                if len(images) == n:
                    break
        if len(images) == before:
            raise RuntimeError('接口返回中没有可用的 PNG/JPEG 图片')
    return images


# ---------------- 配置 ----------------

def load_config():
    cfg = {}
    path = Path(os.environ.get('FIGGEN_CONFIG') or DEFAULT_CONFIG).expanduser().resolve()
    if path.is_file():
        if SKILLS_ROOT == path or SKILLS_ROOT in path.parents:
            sys.exit(f'配置文件位于技能仓库目录内（{path}），会随仓库公开。移到 {DEFAULT_CONFIG} 后再运行')
        cfg.update(json.loads(path.read_text(encoding='utf-8')))
    for key, env in [('provider', 'FIGGEN_PROVIDER'), ('api_key', 'FIGGEN_API_KEY'),
                     ('model', 'FIGGEN_MODEL'), ('base_url', 'FIGGEN_BASE_URL')]:
        if os.environ.get(env):
            cfg[key] = os.environ[env]
    return cfg


def scrub(text, cfg):
    """从要显示或记录的文字中去掉密钥与接口地址。"""
    for k in ('api_key', 'base_url'):
        v = cfg.get(k)
        if v:
            text = text.replace(v, f'<{k}>')
    return text


SETUP_HINT = ('openai-images 配置：在仓库外的 ~/.claude/secrets/imagegen.json 填 provider、api_key、model、base_url；'
              '也可用 FIGGEN_* 环境变量。示例见 paper-figure/README.md。')


def config_issue(cfg):
    name = cfg.get('provider')
    if name not in PROVIDERS:
        return '服务商未设置或没有适配函数'
    required = ('api_key', 'base_url', 'model') if name == 'openai-images' else ('api_key',)
    missing = [key for key in required if not isinstance(cfg.get(key), str) or not cfg[key].strip()]
    return '缺少配置项：' + '、'.join(missing) if missing else ''


def status(_args):
    cfg = load_config()
    name = cfg.get('provider')
    print(f'服务商：{name or "未设置"}；适配函数：{"有" if name in PROVIDERS else "无"}（已登记：{sorted(PROVIDERS) or "无"}）')
    print(f'密钥：{"已设置" if cfg.get("api_key") else "未设置"}；模型：{cfg.get("model") or "未设置"}；'
          f'接口地址：{"已设置" if cfg.get("base_url") else "未设置"}')
    issue = config_issue(cfg)
    print(f'尚不能自动出图（{issue}）：make 只写出提示词，由用户在自选模型中出图' if issue
          else '可以自动出图')
    if issue:
        print(SETUP_HINT)
    return 2 if issue else 0


# ---------------- 出图 ----------------

def build_prompt(args):
    desc = Path(args.prompt_file).read_text(encoding='utf-8').strip()
    style = Path(args.style_file).read_text(encoding='utf-8').strip() if args.style_file else ''
    base = TRANSPARENT if getattr(args, 'transparent', False) else BASE
    parts = [p for p in (style, desc, base, '' if args.allow_text else NO_TEXT, f'Aspect ratio {args.ratio}.') if p]
    prompt = '\n\n'.join(parts)
    if not args.allow_text and re.search(r'[一-鿿]', desc + style):
        sys.exit('提示词中有中文。提示词用英文只描述画面，图中不带文字；标签进页面后用文本框叠加。'
                 '确需模型写字时加 --allow-text，并在检查时逐字核对')
    return prompt


def make(args):
    if args.ratio not in RATIOS:
        sys.exit(f'宽高比取 {sorted(RATIOS)} 之一')
    if args.n < 1:
        sys.exit('--n 必须为正整数')
    out = Path(args.out).resolve()
    if SKILLS_ROOT == out or SKILLS_ROOT in out.parents:
        sys.exit('输出目录不能在技能仓库内；放到本次幻灯片目录的 figs/gen/<标签>/')
    out.mkdir(parents=True, exist_ok=True)
    prompt = build_prompt(args)
    (out / 'prompt.txt').write_text(prompt + '\n', encoding='utf-8')
    cfg = load_config()
    if args.model:
        cfg['model'] = args.model
    if args.transparent:
        cfg['background'] = 'transparent'
    issue = config_issue(cfg)
    if issue:
        print(f'接口尚未配置（{issue}），未出图。提示词已写入 {out / "prompt.txt"}：交给用户在自选模型中出 {args.n} 张，'
              f'宽高比 {args.ratio}，图放回 {out}')
        print(SETUP_HINT)
        return 2
    refs = [Path(r).resolve() for r in args.ref or []]
    try:
        images = PROVIDERS[cfg['provider']](cfg, prompt, args.ratio, args.n, refs)
        if not images or len(images) != args.n or not all(isinstance(blob, bytes) and blob for blob in images):
            raise RuntimeError(f'要求 {args.n} 张图片，适配函数未返回足量的非空图片')
    except Exception as e:  # 异常信息可能带地址或请求头，去掉后再显示
        detail = scrub(f'{type(e).__name__}: {e}', cfg)
        if args.transparent and re.search(r'HTTP 4\d\d', detail) and re.search(r'background|output_format|transparent', detail, re.I):
            detail += '；请确认该接口与模型支持透明背景 PNG，或换用支持的模型'
        sys.exit('出图失败：' + detail)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    files = []
    for i, blob in enumerate(images, 1):
        ext = 'png' if blob[:8] == b'\x89PNG\r\n\x1a\n' else 'jpg'
        f = out / f'{stamp}-{i}.{ext}'
        f.write_bytes(blob)
        files.append({'file': f.name, 'sha256': hashlib.sha256(blob).hexdigest()})
    record = {'time': stamp, 'provider': cfg.get('provider'), 'model': cfg.get('model'), 'ratio': args.ratio,
              'n': args.n, 'refs': [r.name for r in refs], 'prompt': prompt, 'files': files}
    log = out / 'record.json'
    history = json.loads(log.read_text(encoding='utf-8')) if log.is_file() else []
    history.append(record)
    log.write_text(json.dumps(history, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'已出 {len(files)} 张 → {out}')
    for x in files:
        print('  ' + x['file'])
    print('逐张看图后选定，按检查项核对；选中的文件名记入图件工作记录')
    return 0


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    sp = ap.add_subparsers(dest='cmd', required=True)
    sp.add_parser('status')
    m = sp.add_parser('make')
    m.add_argument('--prompt-file', required=True, help='画面描述（英文），UTF-8 文本文件')
    m.add_argument('--out', required=True, help='输出目录，如 figs/gen/<标签>')
    m.add_argument('--ratio', default='16:9')
    m.add_argument('--n', type=int, default=3, help='候选张数')
    m.add_argument('--style-file', help='整套材料共用的风格前缀（英文）')
    m.add_argument('--ref', nargs='*', help='参考图：已确认的样张图，用来保持风格一致')
    m.add_argument('--model', help='临时换用的模型名，覆盖配置')
    m.add_argument('--allow-text', action='store_true', help='允许图中带文字（默认不带）')
    m.add_argument('--transparent', action='store_true', help='透明背景 PNG（图标、抠图素材；接口须支持 background 参数）')
    args = ap.parse_args()
    sys.exit({'status': status, 'make': make}[args.cmd](args))


if __name__ == '__main__':
    main()
