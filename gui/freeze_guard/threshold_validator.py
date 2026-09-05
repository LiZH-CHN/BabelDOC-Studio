"""阈值约束校验器

实现 spec 5.1.1 规则4 阈值与检查间隔关系规则，启动期校验避免
首次检查即误判（根因4）。
"""
from gui.freeze_guard.freeze_diagnosis import FreezeConfig


class ThresholdValidator:
    """阈值约束校验器（design 策略4、2.2.2）。

    启动冻结监测前校验 freeze_threshold_s > check_interval_s，
    非法则禁止启动并提示修正配置（spec 5.1.3 异常场景3）。
    """

    @staticmethod
    def validate(config: FreezeConfig) -> tuple[bool, str]:
        """校验冻结阈值必须显著大于看门狗检查间隔。

        Returns:
            (合法, 原因)：合法返回 (True, "")，非法返回 (False, 原因说明)。
        """
        if config.freeze_threshold_s <= config.check_interval_s:
            return (
                False,
                f"冻结阈值({config.freeze_threshold_s}s)必须大于检查间隔"
                f"({config.check_interval_s}s)，否则首次检查即可能误判",
            )
        return (True, "")