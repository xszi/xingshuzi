"""文案二创：调用阿里云百炼（DashScope）DeepSeek 模型改写小红书文案。"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

DEFAULT_BASE_URL = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
# 百炼上 DeepSeek 的候选模型，按“越新越前”顺序尝试，可用 DASHSCOPE_MODEL 覆盖
DEFAULT_MODELS = ('deepseek-v4.1-flash', 'deepseek-v4-pro', 'deepseek-v3.2-think')

SYSTEM_PROMPT = (
    '你是小红书爆款文案编辑，负责在保留原文核心信息的前提下做二创改写。'
    '要求：口语化、有情绪和场景感，分段清晰；保留原文中的所有 #话题 标签；'
    '只输出改写后的正文，不要解释、不要加标题、不要使用 Markdown 格式。'
)


class RewriteError(RuntimeError):
    pass


class _ModelUnavailable(Exception):
    pass


def _post_chat(base_url: str, api_key: str, model: str, content: str, prompt: str) -> str:
    payload = json.dumps(
        {
            'model': model,
            'messages': [
                {'role': 'system', 'content': SYSTEM_PROMPT},
                {'role': 'user', 'content': f'改写要求：{prompt}\n\n原文：\n{content}'},
            ],
            'temperature': 0.8,
            'max_tokens': 2000,
        }
    ).encode('utf-8')
    request = urllib.request.Request(
        f'{base_url.rstrip("/")}/chat/completions',
        data=payload,
        headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
        },
        method='POST',
    )

    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            body = json.load(response)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode('utf-8', 'ignore')
        if exc.code in (400, 404) and 'model' in raw.lower():
            raise _ModelUnavailable(raw[:200]) from exc
        raise RewriteError(f'百炼接口返回 {exc.code}：{raw[:200]}') from exc
    except Exception as exc:
        raise RewriteError(f'调用百炼失败：{exc}') from exc

    try:
        text = body['choices'][0]['message']['content']
    except (KeyError, IndexError, TypeError) as exc:
        raise RewriteError('百炼返回结果格式异常') from exc
    text = (text or '').strip()
    if not text:
        raise RewriteError('模型没有返回内容，请调整提示词后重试')
    return text


def rewrite_content(
    content: str,
    prompt: str,
    *,
    api_key: str,
    models: tuple[str, ...] = DEFAULT_MODELS,
    base_url: str = DEFAULT_BASE_URL,
) -> dict:
    text = (content or '').strip()
    tip = (prompt or '').strip()
    if not text:
        raise RewriteError('文案不能为空')
    if not tip:
        raise RewriteError('请填写二创提示词')
    if not api_key:
        raise RewriteError('未配置百炼 API Key，请在 server/.env 设置 DASHSCOPE_API_KEY')

    last_error = ''
    for model in models:
        try:
            result = _post_chat(base_url, api_key, model, text, tip)
            return {'content': result[:1000], 'model': model}
        except _ModelUnavailable as exc:
            last_error = str(exc)
    raise RewriteError(f'百炼上没有可用的 DeepSeek 模型，请检查 DASHSCOPE_MODEL：{last_error}')
