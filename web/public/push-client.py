#!/usr/bin/env python3
"""本地推送客户端：从线上服务器拉取草稿推送任务，用本机 Chrome Playwright 填入。

用法:
  # 常驻轮询（推荐）
  python3 push-client.py --server http://120.76.247.123:5001

  # 单次拉取：拿到一条就执行然后退出
  python3 push-client.py --server http://120.76.247.123:5001 --once

  # 指定 Chrome 调试端口（默认 9222）
  python3 push-client.py --server http://120.76.247.123:5001 --cdp 9222

前置:
  pip install pillow playwright
  python3 -m playwright install chromium        # 或者用系统 Chrome 加 --remote-debugging-port=9222 启动
  # 推荐方式（复用日常 Chrome 登录态）:
  /Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome --remote-debugging-port=9222
"""
from __future__ import annotations

import argparse
import json
import queue
import sys
import threading
import time
import urllib.request
import urllib.error
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageFilter


MAX_IMAGES = 18
MAX_TITLE = 20
MAX_CONTENT = 1000
MAX_REMOTE_IMAGE_BYTES = 10 * 1024 * 1024

FILE_INPUT_SELECTORS = ('input[type="file"][accept*="image"]', 'input[type="file"]')
TITLE_SELECTORS = (
    'input[placeholder*="标题"]',
    'input[placeholder*="填写标题"]',
    'input[maxlength="20"]',
    'input.d-text',
    '.title-input input',
    '.publish-title input',
)
CONTENT_SELECTORS = (
    'div.ql-editor',
    '.ql-editor',
    "div[contenteditable='true']",
    "[contenteditable='true']",
    '#post-textarea',
)
LOGIN_HINTS = ('扫码登录', '验证码登录', '登录后查看')

WORKER = f'local-client-{Path.home().name}'


# ──────────────────── 图片处理（从 server 复用） ────────────────────

def _download_image(url: str, out_path: Path) -> Path:
    if urlsplit(url).scheme not in ('http', 'https'):
        raise RuntimeError(f'不支持的配图地址: {url}')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = resp.read(MAX_REMOTE_IMAGE_BYTES + 1)
    if len(data) > MAX_REMOTE_IMAGE_BYTES:
        raise RuntimeError(f'配图 {url} 超过 10MB')
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    return out_path


def _fit_3x4(source: Image.Image) -> Image.Image:
    """等比内嵌 + 模糊补边到 3:4，不裁掉主体。"""
    image = source.convert('RGB')
    target_w, target_h = 1080, 1440
    sw, sh = image.size

    scale = max(target_w / sw, target_h / sh)
    bg = image.resize((max(1, round(sw * scale)), max(1, round(sh * scale))), Image.LANCZOS)
    left = (bg.width - target_w) // 2
    top = (bg.height - target_h) // 2
    bg = bg.crop((left, top, left + target_w, top + target_h)).filter(ImageFilter.GaussianBlur(28))

    scale = min(target_w / sw, target_h / sh)
    fg = image.resize((max(1, round(sw * scale)), max(1, round(sh * scale))), Image.LANCZOS)
    bg.paste(fg, ((target_w - fg.width) // 2, (target_h - fg.height) // 2))
    return bg


def prepare_images(image_urls: list[str], work_dir: Path) -> list[Path]:
    if len(image_urls) > MAX_IMAGES:
        raise RuntimeError(f'图片最多 {MAX_IMAGES} 张')
    out_dir = work_dir / 'images'
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for i, url in enumerate(image_urls, start=1):
        if not url:
            continue
        raw = _download_image(url, out_dir / f'{i:02d}_raw.bin')
        with Image.open(raw) as img:
            converted = _fit_3x4(img)
        out = out_dir / f'{i:02d}.png'
        converted.save(out, 'PNG', optimize=True)
        results.append(out)
    return results


# ──────────────────── HTTP 客户端 ────────────────────

def _urljoin(base: str, path: str) -> str:
    return base.rstrip('/') + (path if path.startswith('/') else '/' + path)


def http_get(url: str, headers: dict | None = None):
    req = urllib.request.Request(url, headers=headers or {}, method='GET')
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())


def http_post(url: str, body: dict, headers: dict | None = None):
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode('utf-8'),
        headers={**{'Content-Type': 'application/json'}, **(headers or {})},
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:
            return {'code': e.code, 'msg': e.reason}


def fetch_next(server: str) -> dict | None:
    try:
        resp = http_get(_urljoin(server, '/api/xhs-posts/push-next'), {'X-Worker': WORKER})
    except Exception as e:
        print(f'  [网络错误] 拉取任务失败: {e}')
        return None
    if resp.get('code') != 200 or not resp.get('data'):
        return None
    return resp['data']


def report(server: str, queue_id: int, status: str, message: str = '') -> None:
    http_post(_urljoin(server, f'/api/xhs-posts/push-complete/{queue_id}'), {
        'status': status,
        'message': message,
    })


# ──────────────────── Playwright 推送 ────────────────────

PUBLISH_URL = 'https://creator.xiaohongshu.com/publish/publish?source=official&from=menu&target=image'


def _first_attached(page, selectors, timeout_ms=30000):
    deadline = time.time() + timeout_ms / 1000
    while time.time() < deadline:
        for s in selectors:
            try:
                loc = page.locator(s).first
                if loc.count() > 0 and loc.is_attached():
                    return loc
            except Exception:
                pass
        try:
            page.wait_for_timeout(400)
        except Exception:
            return None
    return None


def _first(page, selectors, timeout_ms):
    deadline = time.time() + timeout_ms / 1000
    while time.time() < deadline:
        for s in selectors:
            try:
                loc = page.locator(s).first
                if loc.count() > 0 and loc.is_visible():
                    return loc
            except Exception:
                pass
        try:
            page.wait_for_timeout(500)
        except Exception:
            return None
    return None


def _image_count(page) -> int:
    try:
        return page.locator('.img-idx').count()
    except Exception:
        return 0


def _is_login_page(page) -> bool:
    try:
        if 'login' in page.url:
            return True
        return any(page.locator(f'text={h}').count() > 0 for h in LOGIN_HINTS)
    except Exception:
        return False


def _wait_publish_ready(page, timeout=30):
    page.goto(PUBLISH_URL, wait_until='domcontentloaded', timeout=60000)
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if _is_login_page(page):
                return 'login'
            for s in FILE_INPUT_SELECTORS:
                if page.locator(s).count() > 0:
                    return 'ready'
            page.wait_for_timeout(500)
        except Exception:
            return 'timeout'
    return 'timeout'


def _type_content(page, content: str) -> None:
    lines = content.split('\n')
    for i, line in enumerate(lines):
        if line:
            page.keyboard.insert_text(line)
        if i < len(lines) - 1:
            page.keyboard.press('Enter')


def push_via_cdp(images: list[Path], title: str, content: str, cdp_port: int) -> str:
    """接管指定调试端口的 Chrome，填完返回状态字符串。"""
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        raise RuntimeError(f'Playwright 不可用: {e}\npip install playwright && python3 -m playwright install chromium')

    cdp = f'http://127.0.0.1:{cdp_port}'
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(cdp)
        context = browser.contexts[0] if browser.contexts else browser.new_context()
        page = context.pages[0] if context.pages else context.new_page()

        state = _wait_publish_ready(page)
        if state == 'login':
            return 'login'
        if state != 'ready':
            raise RuntimeError('小红书发布页加载超时')

        # 一次性上传全部图片
        if images:
            fi = _first_attached(page, FILE_INPUT_SELECTORS, 30000)
            if fi is None:
                raise RuntimeError('没找到图片上传入口')
            fi.set_input_files([str(p) for p in images])
            deadline = time.time() + 90
            expected = len(images)
            while time.time() < deadline:
                if _image_count(page) >= expected:
                    break
                page.wait_for_timeout(400)

        # 填标题
        title_el = _first(page, TITLE_SELECTORS, 60000 if images else 3000)
        if title_el is None:
            if images:
                raise RuntimeError('没找到标题输入框')
            raise RuntimeError('没有配图，小红书需要至少一张图才能填写标题')
        title_el.click()
        title_el.fill(title[:MAX_TITLE])

        # 填正文
        body_el = _first(page, CONTENT_SELECTORS, 30000)
        if body_el is None:
            raise RuntimeError('没找到正文输入框')
        body_el.click()
        body_el.fill('')  # 清空
        _type_content(page, content[:MAX_CONTENT])

        return 'filled'


# ──────────────────── 主循环 ────────────────────

def process_once(server: str, cdp_port: int) -> bool:
    """拉一条任务、执行、上报。返回是否执行过（有任务）。"""
    task = fetch_next(server)
    if task is None:
        return False

    qid = task['id']
    title = task.get('title') or ''
    content = task.get('content') or ''
    image_urls = task.get('images') or []

    print(f'[{qid}] post_id={task["post_id"]} 标题={title[:25]} 图={len(image_urls)}')

    work_dir = Path.home() / '.xingshuzi-push' / str(qid)
    try:
        images = prepare_images(image_urls, work_dir) if image_urls else []
    except Exception as e:
        print(f'[{qid}] 图片准备失败: {e}')
        report(server, qid, 'failed', f'图片准备失败: {e}')
        return True

    try:
        result = push_via_cdp(images, title, content, cdp_port)
    except Exception as e:
        print(f'[{qid}] 推送失败: {type(e).__name__}: {e}')
        report(server, qid, 'failed', f'{type(e).__name__}: {e}')
        return True

    if result == 'login':
        print(f'[{qid}] 需要登录，请扫码后重新拉取')
        # 重置回 pending 让用户重试
        http_post(_urljoin(server, f'/api/xhs-posts/push-queue/{qid}/retry'), {})
        return True

    print(f'[{qid}] 已填到浏览器，请手动点"存草稿"')
    report(server, qid, 'done', f'已填到浏览器（{len(images)}张图），待人工存草稿')
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--server', required=True, help='线上后端地址，例 http://120.76.247.123:5001')
    p.add_argument('--cdp', type=int, default=9222, help='本机 Chrome 调试端口（默认 9222）')
    p.add_argument('--interval', type=int, default=15, help='轮询间隔秒数（默认 15）')
    p.add_argument('--once', action='store_true', help='拉一次就退出')
    args = p.parse_args()

    print(f'客户端启动: server={args.server} cdp=9222 轮询={args.interval}s')
    print(f'确保 Chrome 已用 --remote-debugging-port={args.cdp} 启动')

    if args.once:
        found = process_once(args.server, args.cdp)
        sys.exit(0 if found else 1)

    while True:
        try:
            found = process_once(args.server, args.cdp)
        except KeyboardInterrupt:
            print('\n退出')
            break
        except Exception as e:
            print(f'[循环错误] {e}')
            found = False

        try:
            time.sleep(args.interval if not found else 3)
        except KeyboardInterrupt:
            print('\n退出')
            break


if __name__ == '__main__':
    main()
