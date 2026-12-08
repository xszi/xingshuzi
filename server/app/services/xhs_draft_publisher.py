"""小红书草稿填表：只上传图片、填写标题正文，绝不保存或发布。"""
from __future__ import annotations

import io
import queue
import re
import subprocess
import threading
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

from PIL import Image, ImageFilter


PUBLISH_URL = 'https://creator.xiaohongshu.com/publish/publish?source=official&from=menu&target=image'
TARGET_SIZE = (1080, 1440)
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
    '.el-input__inner',
)
CONTENT_SELECTORS = (
    'div.ql-editor',
    '.ql-editor',
    "div[contenteditable='true']",
    "[contenteditable='true']",
    '#post-textarea',
)
LOGIN_HINTS = ('扫码登录', '验证码登录', '登录后查看')


class XhsError(RuntimeError):
    pass


@dataclass
class PushResult:
    status: str
    message: str
    url: str = ''
    image_count: int = 0


def _fit_3x4(source: Image.Image) -> Image.Image:
    """沿用参考项目的等比内嵌和模糊补边，不裁掉原图主体。"""
    image = source.convert('RGB')
    target_w, target_h = TARGET_SIZE
    source_w, source_h = image.size

    scale = max(target_w / source_w, target_h / source_h)
    background = image.resize(
        (max(1, round(source_w * scale)), max(1, round(source_h * scale))),
        Image.LANCZOS,
    )
    left = (background.width - target_w) // 2
    top = (background.height - target_h) // 2
    background = background.crop((left, top, left + target_w, top + target_h))
    background = background.filter(ImageFilter.GaussianBlur(28))

    scale = min(target_w / source_w, target_h / source_h)
    foreground = image.resize(
        (max(1, round(source_w * scale)), max(1, round(source_h * scale))),
        Image.LANCZOS,
    )
    background.paste(
        foreground,
        ((target_w - foreground.width) // 2, (target_h - foreground.height) // 2),
    )
    return background


def _local_upload(url: str, upload_folder: Path) -> Path | None:
    parsed = urlsplit(url)
    if not parsed.path.startswith('/uploads/'):
        return None
    relative = unquote(parsed.path[len('/uploads/'):])
    root = upload_folder.resolve()
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise XhsError('配图路径无效') from exc
    return candidate if candidate.is_file() else None


def _download_image(url: str) -> io.BytesIO:
    if urlsplit(url).scheme not in ('http', 'https'):
        raise XhsError(f'不支持的配图地址：{url}')
    request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = response.read(MAX_REMOTE_IMAGE_BYTES + 1)
    except Exception as exc:
        raise XhsError(f'配图下载失败：{url}') from exc
    if len(data) > MAX_REMOTE_IMAGE_BYTES:
        raise XhsError('单张配图不能超过 10MB')
    if not data:
        raise XhsError('下载到的配图为空')
    return io.BytesIO(data)


def _open_image(source) -> Image.Image:
    try:
        with Image.open(source) as image:
            return image.convert('RGB')
    except Exception as exc:
        raise XhsError('配图不是可识别的图片') from exc


def prepare_images(
    image_urls: list[str], work_dir: Path, upload_folder: Path,
) -> list[Path]:
    """按原顺序准备发布安排里的配图，不生成任何封面。"""
    if len(image_urls) > MAX_IMAGES:
        raise XhsError(f'配图最多 {MAX_IMAGES} 张')

    output_dir = work_dir / 'images'
    output_dir.mkdir(parents=True, exist_ok=True)
    images: list[Path] = []
    for index, url in enumerate(image_urls, start=1):
        if not url:
            continue
        local = _local_upload(url, upload_folder)
        if local is not None:
            source = local
        elif urlsplit(url).scheme in ('http', 'https'):
            source = _download_image(url)
        else:
            raise XhsError(f'第 {index} 张配图不存在：{url}')

        try:
            converted = _fit_3x4(_open_image(source))
        except XhsError as exc:
            raise XhsError(f'第 {index} 张配图处理失败：{exc}') from exc
        output = output_dir / f'{len(images) + 1:02d}.png'
        converted.save(output, 'PNG', optimize=True)
        images.append(output)
    return images


def _is_target_closed(message: str) -> bool:
    return any(
        text in message
        for text in ('TargetClosedError', 'Target closed', 'Target page, context or browser has been closed')
    )


class _Task:
    def __init__(self, payload: dict):
        self.payload = payload
        self.done = threading.Event()
        self.result: PushResult | None = None
        self.error: str | None = None


class XhsSession:
    """参考项目的常驻后台线程：所有 Playwright 操作在同一线程串行执行。"""

    def __init__(self, profile_dir: Path, cdp_endpoint: str, chrome_bin: str):
        self.profile_dir = profile_dir
        self.cdp_endpoint = cdp_endpoint.rstrip('/')
        self.chrome_bin = chrome_bin
        self._queue: queue.Queue[_Task | None] = queue.Queue()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._context = None
        self._browser = None
        self._page = None
        self._fatal: str | None = None

    def ensure_started(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._fatal = None
            self._thread = threading.Thread(target=self._run, name='xhs-draft-browser', daemon=True)
            self._thread.start()

    def _wait_cdp(self, timeout: int = 40) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f'{self.cdp_endpoint}/json/version', timeout=1) as response:
                    if response.status == 200:
                        return True
            except Exception:
                pass
            time.sleep(0.4)
        return False

    def _launch(self, playwright):
        # 优先挂到参考项目或本工具已经打开的 Chrome，复用登录态，只新增标签页。
        try:
            browser = playwright.chromium.connect_over_cdp(self.cdp_endpoint)
            context = browser.contexts[0] if browser.contexts else browser.new_context()
            return context, browser
        except Exception:
            pass

        self.profile_dir.mkdir(parents=True, exist_ok=True)
        if Path(self.chrome_bin).is_file():
            port = urlsplit(self.cdp_endpoint).port or 9222
            try:
                subprocess.Popen(
                    [
                        self.chrome_bin,
                        f'--user-data-dir={self.profile_dir}',
                        f'--remote-debugging-port={port}',
                        '--no-first-run',
                        '--no-default-browser-check',
                        '--disable-blink-features=AutomationControlled',
                        '--start-maximized',
                        'about:blank',
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                if self._wait_cdp():
                    browser = playwright.chromium.connect_over_cdp(self.cdp_endpoint)
                    context = browser.contexts[0] if browser.contexts else browser.new_context()
                    return context, browser
            except Exception:
                pass

        kwargs = {
            'user_data_dir': str(self.profile_dir),
            'headless': False,
            'viewport': {'width': 1440, 'height': 900},
            'args': ['--disable-blink-features=AutomationControlled', '--start-maximized'],
        }
        last_error = None
        for extra in ({'channel': 'chrome'}, {}):
            try:
                return playwright.chromium.launch_persistent_context(**kwargs, **extra), None
            except Exception as exc:
                last_error = exc
        raise XhsError(f'启动浏览器失败，请确认本机 Chrome 可用：{last_error}')

    def _run(self) -> None:
        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:
            self._fatal = f'Playwright 不可用：{exc}'
            return

        try:
            with sync_playwright() as playwright:
                self._context, self._browser = self._launch(playwright)
                if self._browser is not None:
                    # CDP 挂载：不新建标签，优先接管用户已打开的小红书创作页。
                    self._page = None
                else:
                    self._page = self._context.pages[0] if self._context.pages else self._context.new_page()

                while True:
                    task = self._queue.get()
                    if task is None:
                        break
                    try:
                        task.result = self._push(task.payload)
                    except Exception as exc:
                        task.error = f'{type(exc).__name__}: {exc}'
                    finally:
                        task.done.set()
                    if not self._alive():
                        break

                if self._browser is None:
                    try:
                        self._context.close()
                    except Exception:
                        pass
                # CDP 挂载的浏览器不归本进程关闭，填好的页面留给用户。
        except Exception as exc:
            self._fatal = f'浏览器会话异常退出：{type(exc).__name__}: {exc}'

    def _alive(self) -> bool:
        try:
            self._context.pages
            return True
        except Exception:
            return False

    def _find_creator_page(self):
        """优先复用用户自己打开的小红书创作页标签。"""
        try:
            for candidate in self._context.pages:
                if candidate.is_closed():
                    continue
                if '/publish' in (candidate.url or ''):
                    return candidate
        except Exception:
            return None
        return None

    def _current_page(self):
        if self._page is not None and not self._page.is_closed():
            return self._page
        page = self._find_creator_page()
        if page is not None:
            self._page = page
            return page
        self._page = self._context.new_page()
        return self._page

    def submit(self, payload: dict, timeout: float = 600.0) -> PushResult:
        last_error = '浏览器操作失败'
        for attempt in (1, 2):
            self.ensure_started()
            task = _Task(payload)
            self._queue.put(task)
            deadline = time.time() + timeout
            while not task.done.wait(0.4):
                if self._fatal or time.time() > deadline:
                    break

            if task.done.is_set() and task.error is None and task.result is not None:
                return task.result
            if task.error:
                last_error = task.error
            elif self._fatal:
                last_error = self._fatal
            else:
                last_error = '浏览器操作超时，请查看浏览器窗口状态'

            if attempt == 1 and _is_target_closed(last_error):
                if self._thread is not None:
                    self._thread.join(timeout=20)
                continue
            break
        raise XhsError(last_error)

    def _goto_publish(self, page) -> str:
        # 用户已经打开创作页时沿用当前标签，不重新导航，避免丢失已填内容。
        if '/publish' not in (page.url or ''):
            page.goto(PUBLISH_URL, wait_until='domcontentloaded', timeout=60000)
        deadline = time.time() + 25
        while time.time() < deadline:
            try:
                if self._is_login_page(page):
                    return 'login'
                for selector in FILE_INPUT_SELECTORS:
                    if page.locator(selector).count() > 0:
                        return 'ready'
                page.wait_for_timeout(500)
            except Exception:
                return 'timeout'
        return 'timeout'

    def _push(self, payload: dict) -> PushResult:
        page = self._current_page()
        images: list[Path] = payload['images']
        title = (payload['title'] or '').strip()[:MAX_TITLE]
        content = (payload['content'] or '').strip()[:MAX_CONTENT]

        state = self._goto_publish(page)
        if state == 'login':
            return PushResult(
                'need_login',
                '请在刚打开的浏览器窗口中扫码登录，登录后回到日历重新推送。',
                page.url,
                len(images),
            )
        if state != 'ready':
            raise XhsError('小红书发布页加载超时，请在浏览器中检查页面后重试')

        uploaded = 0
        if images:
            file_input = self._first_attached(page, FILE_INPUT_SELECTORS, 30000)
            if file_input is None:
                raise XhsError('没找到图片上传入口，可能页面已改版；浏览器已保留，可手动上传')
            file_input.set_input_files([str(p) for p in images])
            deadline = time.time() + 90
            expected = len(images)
            while time.time() < deadline:
                if self._image_count(page) >= expected:
                    break
                page.wait_for_timeout(400)
            actual = self._image_count(page)
            uploaded = actual
        uploaded_text = f'已一次性上传 {uploaded} 张配图' if uploaded else '当前安排没有配图'

        title_element = self._first(page, TITLE_SELECTORS, 90000 if images else 3000)
        if title_element is None:
            reason = (
                '没找到标题输入框'
                if images
                else '当前安排没有配图，小红书编辑器需要至少一张图片才能填写标题和文案'
            )
            return PushResult('partial', f'{reason}；请在浏览器中手动补全，尚未保存。', page.url, uploaded)

        try:
            title_element.click()
            title_element.fill(title)
            if title_element.input_value() != title:
                raise XhsError('标题填写后校验不一致')
        except Exception as exc:
            return PushResult(
                'partial',
                f'{uploaded_text}，但标题填写失败：{exc}；尚未保存。',
                page.url,
                uploaded,
            )

        body_element = self._first(page, CONTENT_SELECTORS, 30000)
        if body_element is None:
            return PushResult(
                'partial',
                f'{uploaded_text}，标题已填写，但没找到正文输入框；请手动补全文案，尚未保存。',
                page.url,
                uploaded,
            )

        try:
            body_element.click()
            page.keyboard.press('Meta+A')
            page.keyboard.press('Backspace')
            self._type_content(page, content)
            actual_content = body_element.inner_text() or ''
            normalize = lambda value: re.sub(r'\s+', '', value)
            if not actual_content.strip() or normalize(actual_content) != normalize(content):
                raise XhsError('正文填写后校验不一致，请在浏览器中核对')
        except Exception as exc:
            return PushResult(
                'partial',
                f'{uploaded_text}，标题已填写，正文填写不完整：{exc}；尚未保存。',
                page.url,
                uploaded,
            )

        # 硬边界：到此停止，不点击“存草稿”或“发布”，不调用任何保存接口。
        message = f'{uploaded_text}，标题和文案已填好。尚未保存，请在浏览器中人工核对后自己点击“存草稿”。'
        if len((payload['title'] or '').strip()) > MAX_TITLE:
            message += ' 标题已按小红书 20 字限制填入。'
        return PushResult('filled', message, page.url, uploaded)

    @staticmethod
    def _image_count(page) -> int:
        try:
            return page.locator('.img-idx').count()
        except Exception:
            return 0

    def _upload_one(self, page, path: Path, expected_total: int) -> None:
        """一次只上传一张，等缩略图出现后再传下一张。"""
        file_input = self._first_attached(page, FILE_INPUT_SELECTORS, 30000)
        if file_input is None:
            raise XhsError('没找到图片上传入口，可能页面已改版；浏览器已保留，可手动上传')
        file_input.set_input_files(str(path))

        deadline = time.time() + 90
        while time.time() < deadline:
            if self._image_count(page) >= expected_total:
                return
            page.wait_for_timeout(300)
        raise XhsError(f'第 {expected_total} 张配图上传超时，请在浏览器中检查上传状态')

    @staticmethod
    def _type_content(page, content: str) -> None:
        """一次性插入正文，保留原文换行，不做逐字输入。"""
        lines = content.split('\n')
        for index, line in enumerate(lines):
            if line:
                page.keyboard.insert_text(line)
            if index < len(lines) - 1:
                page.keyboard.press('Enter')

    @staticmethod
    def _is_login_page(page) -> bool:
        try:
            if 'login' in page.url:
                return True
            return any(page.locator(f'text={hint}').count() > 0 for hint in LOGIN_HINTS)
        except Exception:
            return False

    @staticmethod
    def _first(page, selectors: tuple[str, ...], timeout_ms: int):
        deadline = time.time() + timeout_ms / 1000
        while time.time() < deadline:
            for selector in selectors:
                try:
                    locator = page.locator(selector).first
                    if locator.count() > 0 and locator.is_visible():
                        return locator
                except Exception:
                    continue
            try:
                page.wait_for_timeout(500)
            except Exception:
                return None
        return None

    @staticmethod
    def _first_attached(page, selectors: tuple[str, ...], timeout_ms: int):
        deadline = time.time() + timeout_ms / 1000
        while time.time() < deadline:
            for selector in selectors:
                try:
                    if page.locator(selector).count() > 0:
                        return page.locator(selector).first
                except Exception:
                    continue
            try:
                page.wait_for_timeout(500)
            except Exception:
                return None
        return None


_session: XhsSession | None = None
_session_lock = threading.Lock()


def _get_session(profile_dir: Path, cdp_endpoint: str, chrome_bin: str) -> XhsSession:
    global _session
    with _session_lock:
        if _session is None:
            _session = XhsSession(profile_dir, cdp_endpoint, chrome_bin)
        return _session


def push_draft(
    images: list[Path], title: str, content: str,
    *, profile_dir: Path, cdp_endpoint: str, chrome_bin: str,
) -> dict:
    if not title.strip():
        raise XhsError('标题不能为空')
    if not content.strip():
        raise XhsError('文案不能为空')

    result = _get_session(profile_dir, cdp_endpoint, chrome_bin).submit(
        {'images': images, 'title': title, 'content': content}
    )
    return {
        'status': result.status,
        'message': result.message,
        'url': result.url,
        'image_count': result.image_count,
    }
