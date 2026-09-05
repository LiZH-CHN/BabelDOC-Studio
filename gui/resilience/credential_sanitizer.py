"""凭据脱敏器（spec 4.3、5.1.1 规则3）

确保 API Key/Bearer Token 不出现在错误消息与日志中。
"""
import re

_SK_PATTERN = re.compile(r"sk-[A-Za-z0-9]{20,}")
_BEARER_PATTERN = re.compile(r"Bearer\s+[A-Za-z0-9._-]+", re.IGNORECASE)
_URL_USERINFO_PATTERN = re.compile(
    r"(https?://)[A-Za-z0-9._-]+:[A-Za-z0-9._-]+@",
    re.IGNORECASE,
)


def _mask_token(token: str) -> str:
    """掩码为前后保留少量字符（如 sk-ab...xy）。"""
    if len(token) <= 8:
        return "***"
    return f"{token[:5]}...{token[-2:]}"


class CredentialSanitizer:
    """凭据脱敏器 - 无副作用幂等（spec 4.3.1/4.3.2）"""

    @classmethod
    def sanitize(cls, text: str) -> str:
        """对文本中的三类凭据进行掩码。"""
        if not text:
            return text

        def _sk_repl(m: "re.Match[str]") -> str:
            return _mask_token(m.group(0))

        def _bearer_repl(m: "re.Match[str]") -> str:
            return f"Bearer {_mask_token(m.group(0).split()[1])}"

        def _url_repl(m: "re.Match[str]") -> str:
            return f"{m.group(1)}***:***@"

        text = _SK_PATTERN.sub(_sk_repl, text)
        text = _BEARER_PATTERN.sub(_bearer_repl, text)
        text = _URL_USERINFO_PATTERN.sub(_url_repl, text)
        return text