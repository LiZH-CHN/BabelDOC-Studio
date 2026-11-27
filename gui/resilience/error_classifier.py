"""错误分类与诊断模块（spec 5.1）

异常链根因保真、三级分类、凭据脱敏封装。
"""
import re
from abc import ABC
from abc import abstractmethod

from gui.resilience.credential_sanitizer import CredentialSanitizer
from gui.resilience.diagnosis import ErrorCategory
from gui.resilience.diagnosis import StructuredErrorDiagnosis

_STATUS_PATTERN = re.compile(r"\b(429|401|404|402|500|502|503|504)\b")

_STATUS_TO_CATEGORY = {
    429: ErrorCategory.RATE_LIMIT,
    401: ErrorCategory.AUTH_FAILURE,
    404: ErrorCategory.MODEL_NOT_FOUND,
    402: ErrorCategory.QUOTA_EXHAUSTED,
    500: ErrorCategory.NETWORK,
    502: ErrorCategory.NETWORK,
    503: ErrorCategory.NETWORK,
    504: ErrorCategory.NETWORK,
}

_SUGGESTIONS = {
    ErrorCategory.RATE_LIMIT: "降低 QPS 或稍后重试",
    ErrorCategory.AUTH_FAILURE: "检查 API Key",
    ErrorCategory.MODEL_NOT_FOUND: "检查模型名",
    ErrorCategory.TIMEOUT: "检查网络或降低 QPS 后重试",
    ErrorCategory.NETWORK: "检查网络连接后重试",
    ErrorCategory.QUOTA_EXHAUSTED: "充值或更换账户",
    ErrorCategory.UNKNOWN: "请查看日志获取详细信息",
}

_KEYWORDS = [
    ("rate limit", ErrorCategory.RATE_LIMIT),
    ("429", ErrorCategory.RATE_LIMIT),
    ("unauthorized", ErrorCategory.AUTH_FAILURE),
    ("401", ErrorCategory.AUTH_FAILURE),
    ("api key", ErrorCategory.AUTH_FAILURE),
    ("model not found", ErrorCategory.MODEL_NOT_FOUND),
    ("404", ErrorCategory.MODEL_NOT_FOUND),
    ("timeout", ErrorCategory.TIMEOUT),
    ("timed out", ErrorCategory.TIMEOUT),
    ("connection", ErrorCategory.NETWORK),
    ("network", ErrorCategory.NETWORK),
    ("quota", ErrorCategory.QUOTA_EXHAUSTED),
    ("billing", ErrorCategory.QUOTA_EXHAUSTED),
    ("402", ErrorCategory.QUOTA_EXHAUSTED),
]


class ErrorClassifier(ABC):
    """错误分类器接口（spec 2.1.2 扩展点设计）"""

    @abstractmethod
    def classify(
        self, exc: BaseException, retries_attempted: int
    ) -> StructuredErrorDiagnosis:
        """对异常进行分类并生成结构化诊断。"""


class DefaultErrorClassifier(ErrorClassifier):
    """默认错误分类器 - 异常链回溯 + 三级分类 + 脱敏封装（spec 5.1.1）"""

    def __init__(self):
        self._sanitizer = CredentialSanitizer

    def classify(
        self, exc: BaseException, retries_attempted: int
    ) -> StructuredErrorDiagnosis:
        try:
            top = exc
            root = self._find_root(exc)
            category = self._categorize(top, root)
            return StructuredErrorDiagnosis(
                category=category,
                root_cause_type=type(root).__name__,
                root_cause_message=self._sanitizer.sanitize(str(root)),
                top_level_type=type(top).__name__,
                top_level_message=self._sanitizer.sanitize(str(top)),
                suggestion=_SUGGESTIONS[category],
                retryable=category.retryable,
                retries_attempted=retries_attempted,
            )
        except Exception:
            return StructuredErrorDiagnosis(
                category=ErrorCategory.UNKNOWN,
                root_cause_type=type(exc).__name__,
                root_cause_message=self._sanitizer.sanitize(str(exc)),
                top_level_type=type(exc).__name__,
                top_level_message=self._sanitizer.sanitize(str(exc)),
                suggestion=_SUGGESTIONS[ErrorCategory.UNKNOWN],
                retryable=False,
                retries_attempted=retries_attempted,
            )

    @staticmethod
    def _find_root(exc: BaseException) -> BaseException:
        """沿 __cause__/__context__ 回溯至根因（spec 5.1.1 规则1）。"""
        root = exc
        seen = set()
        while id(root) not in seen:
            seen.add(id(root))
            cause = getattr(root, "__cause__", None)
            if cause is None:
                cause = getattr(root, "__context__", None)
            if cause is None or cause is root:
                break
            root = cause
        return root

    @staticmethod
    def _extract_status_code(exc: BaseException):
        code = getattr(exc, "status_code", None)
        if isinstance(code, int):
            return code
        match = _STATUS_PATTERN.search(str(exc))
        if match:
            return int(match.group(1))
        return None

    @classmethod
    def _categorize(
        cls, top: BaseException, root: BaseException
    ) -> ErrorCategory:
        for exc_obj in (root, top):
            code = cls._extract_status_code(exc_obj)
            if code and code in _STATUS_TO_CATEGORY:
                return _STATUS_TO_CATEGORY[code]

        for exc_obj in (top, root):
            type_name = type(exc_obj).__name__.lower()
            if "timeout" in type_name:
                return ErrorCategory.TIMEOUT
            if "connection" in type_name:
                return ErrorCategory.NETWORK
            if isinstance(exc_obj, TimeoutError):
                return ErrorCategory.TIMEOUT
            if isinstance(exc_obj, ConnectionError):
                return ErrorCategory.NETWORK

        msg = f"{top} {root}".lower()
        for keyword, category in _KEYWORDS:
            if keyword in msg:
                return category

        return ErrorCategory.UNKNOWN