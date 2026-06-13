"""
共享 API 工具函数

将多个模块中重复的代码模式提取为可复用的工具函数:
- safe_str: 安全字符串转换
- build_api_params: 构建闲鱼 H5 API 标准请求参数
- extract_h5_token: 从 Cookie 字符串中提取 _m_h5_tk token
- extract_response_cookies: 从 HTTP 响应头中解析 Set-Cookie
- serialize_cookies: 将 Cookie 字典序列化为字符串
"""

import time
from typing import Any, Dict, Optional

from loguru import logger


def safe_str(obj: Any) -> str:
    """安全地将对象转换为字符串"""
    try:
        return str(obj)
    except Exception:
        try:
            return repr(obj)
        except Exception:
            return "未知错误"


def build_api_params(api: str, timestamp: Optional[str] = None, **extra) -> Dict[str, str]:
    """构建闲鱼 H5 API 标准请求参数

    Args:
        api: API 名称, 如 'mtop.taobao.idle.pc.detail'
        timestamp: 毫秒级时间戳字符串, 默认自动生成
        **extra: 额外参数, 会合并到返回的字典中
    """
    if timestamp is None:
        timestamp = str(int(time.time() * 1000))
    params = {
        'jsv': '2.7.2',
        'appKey': '34839810',
        't': timestamp,
        'sign': '',
        'v': '1.0',
        'type': 'originaljson',
        'accountSite': 'xianyu',
        'dataType': 'json',
        'timeout': '20000',
        'api': api,
        'sessionOption': 'AutoLoginOnly',
    }
    params.update(extra)
    return params


def extract_h5_token(cookies_str: str) -> str:
    """从 Cookie 字符串中提取 _m_h5_tk token

    返回 token 字符串; 如果不存在则返回空字符串。
    """
    from utils.xianyu_utils import trans_cookies

    cookies = trans_cookies(cookies_str)
    raw = cookies.get('_m_h5_tk', '')
    if raw:
        return raw.split('_')[0]
    return ''


def extract_response_cookies(response) -> Dict[str, str]:
    """从 aiohttp 响应头中解析 Set-Cookie 并返回 {name: value} 字典

    如果没有 Set-Cookie 则返回空字典。
    """
    if 'set-cookie' not in response.headers:
        return {}
    new_cookies: Dict[str, str] = {}
    for cookie in response.headers.getall('set-cookie', []):
        if '=' in cookie:
            name, value = cookie.split(';')[0].split('=', 1)
            new_cookies[name.strip()] = value.strip()
    return new_cookies


def serialize_cookies(cookies: Dict[str, str]) -> str:
    """将 Cookie 字典序列化为 '; ' 分隔的字符串"""
    return '; '.join(f"{k}={v}" for k, v in cookies.items())
