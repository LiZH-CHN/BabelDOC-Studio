"""语言管理器模块

提供中英双语界面支持，通过字典映射实现界面文字切换。
"""
from enum import Enum
from typing import Optional

import json
from pathlib import Path


class Language(Enum):
    """支持的语言"""
    CHINESE = "zh"
    ENGLISH = "en"


# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent

# 配置文件路径（用于持久化语言选择）
LANGUAGE_CONFIG_PATH = PROJECT_ROOT / "language_config.json"


# ============================================================
# 翻译字典
# ============================================================
TRANSLATIONS = {
    "zh": {
        # ---- 主窗口标题和分组 ----
        "app_title": "BabelDOC PDF 翻译工具",
        "group_model_config": "模型配置",
        "group_translation_settings": "翻译设置",
        "group_file_processing": "文件处理",
        "group_advanced_features": "高级功能",
        "group_progress_log": "进度与日志",

        # ---- 模型配置区域 ----
        "provider": "供应商:",
        "select_model": "选择模型:",
        "api_key": "API Key:",
        "base_url": "Base URL:",
        "context": "上下文:",
        "add_model_tooltip": "添加当前配置为自定义模型",
        "del_model_tooltip": "删除选中的自定义模型",
        "verify": "验证",
        "verifying": "验证中...",
        "api_key_placeholder": "请输入您的 API Key...",
        "base_url_placeholder": "https://api.example.com/v1",
        "context_placeholder": "1M/128K/64K",
        "context_tooltip": "预设模型自动填充，自定义模型请手动填写上下文长度\n格式: 1M / 128K / 64K 等",
        "show_api_key": "👁",
        "hide_api_key": "🙈",

        # ---- 翻译设置区域 ----
        "source_language": "源语言:",
        "target_language": "目标语言:",
        "pages": "页面:",
        "pages_placeholder": "留空=全部, 如: 1-10,15",
        "dual_language": "双语",
        "mono_translation": "纯译文",
        "skip_references": "跳过引用",
        "skip_references_tooltip": "跳过 References/参考文献 列表翻译，保持原文。",
        "auto_open_output": "自动打开输出目录",
        "auto_open_output_tooltip": "翻译完成后自动打开输出文件所在目录。",

        # ---- 文件处理区域 ----
        "drag_drop_pdf": "📄 拖拽 PDF 文件到这里",
        "browse": "浏览...",
        "select_output_dir": "选择输出目录...",
        "default_output_dir": "默认: 同输入文件目录",
        "output_will_create": "输出: 将在翻译启动时自动创建",
        "qps": "QPS:",
        "smart_concurrency": "智能并发",
        "smart_concurrency_tooltip": "启用后自动根据模型性能和网络状况动态调整并发数\n禁用后可手动设置QPS值",
        "term": "术语:",
        "term_off": "关闭（跳过术语替换）",
        "term_auto": "自动识别领域",
        "term_tooltip": "启用术语替换会增加约 1 倍处理时间，建议在专业文献翻译时开启。\n关闭 = 不进行术语预处理替换\n自动识别 = 系统扫描前几页判断领域\n选择具体领域 = 加载对应术语库进行预处理替换",

        # ---- 高级功能区域 ----
        "cost": "费用:",
        "cost_not_estimated": "未估算",
        "estimate": "估算",
        "compare": "对比",
        "report": "报告",
        "multi_engine": "多引擎:",
        "multi_engine_label": "多引擎",
        "multi_engine_tooltip": "同时使用多个模型翻译，选择最佳结果",
        "strategy": "策略:",
        "comparison_model": "对比模型:",
        "adaptive": "🧠:",
        "adaptive_label": "自适应",
        "adaptive_tooltip": "从用户反馈中学习翻译风格，越用越准",
        "rules": "规则",
        "stats": "统计",
        "learned_rules": "已学习: {count} 条",
        "learned_rules_0": "已学习: 0 条",
        "ocr": "📷:",
        "ocr_label": "OCR",
        "ocr_tooltip": "启用 OCR 扫描件翻译。\n对应 BabelDOC 参数: config.ocr_workaround = True\n使用 PaddleOCR/Tesseract 识别扫描版 PDF",
        "vision_model": "模型:",
        "ocr_model_tooltip": "选择用于 OCR 的视觉模型。\nGLM-4.6V: 视觉推理增强，支持工具调用\nGLM-4.1V: 轻量视觉推理，适合高并发\nKimi Vision: 支持图片理解",
        "detect_scanned": "检测扫描件",
        "ocr_enabled": "已启用",
        "ocr_disabled": "未启用",
        "image_table_info": "图片/表格由 BabelDOC 自动处理排版 | 请勿在翻译前将 PDF 转为图片 | 复杂图表建议使用视觉模型补充描述",
        "smart_mode_enabled": "[智能] 智能模式已启用，自动优化并发数",
        "qps_tip": "[提示] 免费模型建议 1-3，商用/本地模型可拉满 50",
        "qps_tooltip": "每秒请求数限制。该值越大翻译越快，但可能触发 API 限流。\n不同模型建议值：\n  DeepSeek-V4: 20-50（高并发无限制）\n  DeepSeek-Flash: 20-50\n  GLM-5:      10-25（企业版）/ 3-10（免费版）\n  Kimi-K3:    10-20\n  GPT-5:      5-15（注意 RPM 限额）\n  GPT-4o:     3-10（严格 RPM 限制）\n  Qwen3-Max:  20-50（高并发）\n  LongCat-2.5: 20-50\n  免费/限速模型: 1-5（避免触发限流）\n  本地部署模型: 50（无 API 限额）\n  智能模式: 自动动态调整并发数",

        # ---- 进度与日志区域 ----
        "stage": "阶段:",
        "waiting_start": "等待开始",
        "token": "Token:",
        "time": "时间:",
        "ready": "就绪",
        "preparing": "准备中...",
        "preparing_translation": "正在准备翻译...",

        # ---- 按钮栏 ----
        "start_translation": "▶ 开始翻译",
        "cancel": "取消",
        "output": "📁 输出",
        "quality_check": "质量检查",
        "quality_check_tooltip": "翻译记忆库、术语库、QA 检查",
        "save_config": "保存配置",

        # ---- 状态消息 ----
        "init_translator": "正在初始化翻译器...",
        "init": "初始化翻译器...",
        "translation_started": "[信息] 翻译任务已启动",
        "doc_pages": "[信息] 文档页数: {count} 页",
        "doc_domain": "[标签] 文档领域: {domain}",
        "loaded_terms": "[术语] 已加载 {count} 条领域术语",
        "translating": "翻译中",
        "completed": "完成",
        "error": "错误",
        "cancelling": "正在取消翻译...",

        # ---- 完成/错误消息 ----
        "translation_success": "[成功] 翻译完成!",
        "total_time": "[统计] 总耗时: {time}秒",
        "total_tokens": "[统计] Token: {tokens}",
        "output_file": "[统计] 输出: {path}",
        "total_cost": "[费用] ¥{cost}",
        "cache_hit": "[缓存] 缓存命中: {hits}/{total} ({rate}%)",
        "translation_failed": "[错误] {msg}",
        "network_error": "[错误] 网络异常：{reason}。翻译已暂停，等待网络恢复...",
        "network_resumed": "[成功] 网络恢复，继续翻译（将自动重试失败的段落）",
        "watchdog_timeout": "[错误] 翻译任务超时（300秒无响应），执行安全停止...",
        "retry_warning": "[警告] 检测到限流/超时，第 {n} 次自动重试（等待 {delay}s）: {error}",
        "term_replaced": "[术语] 已应用 {count} 条术语替换",

        # ---- 消息框标题和内容 ----
        "msg_select_pdf": "请选择 PDF 文件",
        "msg_input_api_key": "请输入 API Key",
        "msg_input_base_url": "请输入 Base URL",
        "msg_input_model_name": "请输入模型名称",
        "msg_select_pdf_drag": "请拖入 PDF 文件",
        "msg_format_error": "格式错误",
        "msg_tip": "提示",
        "msg_confirm": "确认删除",
        "msg_confirm_delete": "确定要删除自定义模型 '{name}' 吗？",
        "msg_only_custom": "只能删除自定义模型",
        "msg_add_success": "添加成功",
        "msg_custom_added": "自定义模型 '{name}' 已添加",
        "msg_fill_base_url": "请先填写 Base URL 和模型名称",
        "msg_add_custom_model": "添加自定义模型",
        "msg_input_model_display": "输入模型显示名称:",
        "msg_verification_success": "验证成功",
        "msg_api_connected": "API 连接成功！\n\n测试翻译: \"Hello, world!\"\n结果: \"{result}\"",
        "msg_verification_failed": "验证失败",
        "msg_api_failed": "API 连接失败:\n\n{error}",
        "msg_timeout": "超时",
        "msg_timeout_msg": "翻译任务长时间无响应，已自动停止。\n请检查网络连接或降低 QPS 设置后重试。",
        "msg_network_error": "网络异常 - 翻译已暂停",
        "msg_network_error_detail": "检测到网络连接异常，翻译已自动暂停。\n\n原因：{reason}\n\n翻译将在网络恢复后自动继续，请检查网络连接。",
        "msg_save_success": "保存成功",
        "msg_config_saved": "配置已保存到:\n{path}",
        "msg_save_failed": "保存失败",
        "msg_translation_complete": "完成",
        "msg_translation_done": "翻译已完成!\n\n输出文件: {path}",
        "msg_translation_failed": "翻译失败",
        "msg_auto_open_disabled": "自动打开输出目录功能已禁用。\n请在设置中启用后再试。",
        "msg_no_output_dir": "暂无输出目录，请先选择输入文件",
        "msg_explorer_error": "找不到文件资源管理器 (explorer.exe)",
        "msg_permission_error": "权限不足，无法打开目录",
        "msg_open_dir_error": "打开目录失败:\n{error}",
        "msg_error": "错误",
        "msg_scanned_detected": "检测到扫描件",
        "msg_scanned_detail": "检测到该 PDF 可能是扫描件。\n\n建议:\n1. 确保启用 OCR 功能\n2. 使用支持视觉的模型（如 GLM-4.6V）\n3. 翻译质量可能受影响",
        "msg_text_pdf": "文字版 PDF",
        "msg_text_pdf_detail": "该 PDF 是文字版，可直接翻译。",
        "msg_scanned_status": "[警告] 扫描件",
        "msg_text_status": "[成功] 文字版",
        "msg_scanned_warning": "扫描件检测",
        "msg_cost_estimate": "成本估算",
        "msg_model_cost_comparison": "模型成本对比",
        "msg_cost_report": "成本报告",
        "msg_no_records": "暂无翻译记录",
        "msg_export_report": "导出报告",
        "msg_export_json": "是否导出 JSON 报告？",
        "msg_export_success": "导出成功",
        "msg_export_saved": "报告已保存到: {path}",
        "msg_adaptive_rules": "自适应规则",
        "msg_no_rules": "暂无学习到的规则",
        "msg_learning_stats": "学习统计",
        "msg_import_glossary": "导入术语库",
        "msg_import_complete": "导入完成",
        "msg_import_success": "成功导入 {count} 条术语！\n领域: {domain}\n可在「质量管理」→「术语库」中查看和管理。",
        "msg_import_failed": "导入失败",
        "msg_estimate_failed": "估算失败",
        "msg_select_file_first": "请先选择 PDF 文件",
        "msg_completion_title": "BabelDOC 翻译完成",
        "msg_completion_msg": "文件: {filename}\n耗时: {time}秒 | Token: {tokens}",
        "msg_failure_title": "BabelDOC 翻译失败",
        "msg_failure_msg": "错误: {error}",

        # ---- 质量对话框 ----
        "quality_dialog_title": "翻译质量与记忆管理",
        "tab_translation_memory": "翻译记忆库",
        "tab_glossary": "术语库",
        "tab_qa_scoring": "QA 检查与评分",
        "tab_statistics": "统计信息",
        "close": "关闭",
        "search_tm_placeholder": "搜索源文本或译文...",
        "search_glossary_placeholder": "搜索术语...",
        "language_label": "语言:",
        "add": "添加",
        "import_btn": "导入",
        "export_btn": "导出",
        "clear": "清空",
        "add_term": "添加术语",
        "confirm_clear": "确认清空",
        "confirm_clear_msg": "确定要清空所有翻译记忆吗？此操作不可恢复。",
        "import_tm_title": "导入翻译记忆",
        "import_tm_filter": "JSON Files (*.json);;CSV Files (*.csv);;TMX Files (*.tmx);;All Files (*)",
        "import_done": "导入完成",
        "import_tm_result": "成功导入 {count} 条翻译记忆",
        "export_tm_title": "导出翻译记忆",
        "export_done": "导出完成",
        "export_tm_result": "已导出到: {path}",
        "success": "成功",
        "failed": "失败",
        "tm_added": "翻译记忆条目已添加",
        "tm_add_failed": "添加失败，请检查输入",
        "term_added": "术语已添加",
        "term_add_failed": "添加失败",
        "import_glossary_title": "导入术语库",
        "import_glossary_filter": "CSV Files (*.csv);;JSON Files (*.json);;TBX Files (*.tbx);;All Files (*)",
        "import_glossary_result": "成功导入 {count} 条术语",
        "export_glossary_title": "导出术语库",

        # ---- QA 检查 ----
        "qa_rules_group": "QA 检查规则",
        "qa_empty_translation": "检查空翻译（源文有内容但译文为空）",
        "qa_length_anomaly": "检查译文长度异常（过长或过短）",
        "qa_number_consistency": "检查数字在译文中是否一致",
        "qa_punctuation": "检查标点符号一致性",
        "qa_format_tags": "检查 HTML/格式标签一致性",
        "qa_repeated_words": "检查译文中是否有重复词语",
        "qa_untranslated": "检测可能未翻译的内容",
        "qa_space_consistency": "检查首尾空格一致性",
        "qa_test_group": "快速测试",
        "source_text": "源文:",
        "target_text": "译文:",
        "source_text_placeholder": "输入源文本...",
        "target_text_placeholder": "输入译文...",
        "run_qa_check": "执行 QA 检查",
        "qa_no_issues": '[成功] 未发现质量问题',
        "qa_issues_found": "发现问题:",

        # ---- 统计信息 ----
        "tm_stats_group": "翻译记忆库统计",
        "glossary_stats_group": "术语库统计",
        "total_entries": "总条目数: {count}",
        "total_usage": "总使用次数: {count}",
        "by_language": "语言对: {langs}",
        "by_domain": "领域: {domains}",
        "total_terms": "总术语数: {count}",

        # ---- 添加记忆/术语对话框 ----
        "add_tm_title": "添加翻译记忆",
        "source_text_label": "源文本:",
        "target_text_label": "译文:",
        "source_lang_label": "源语言:",
        "target_lang_label": "目标语言:",
        "domain_label": "领域:",
        "domain_placeholder": "领域（如：医学、法律、IT）",
        "ok": "确定",
        "cancel_btn": "取消",
        "add_glossary_title": "添加术语",
        "term_label": "术语:",
        "translation_label": "翻译:",
        "description_label": "描述:",
        "description_placeholder": "描述（可选）",
        "case_sensitive": "区分大小写",

        # ---- 系统通知 ----
        "tray_tooltip": "BabelDOC 翻译工具",
        "tray_unavailable": "系统托盘不可用，跳过创建 QSystemTrayIcon",
        "window_active_skip": "窗口处于活跃状态，跳过系统通知: {title}",
        "notification_failed": "QSystemTrayIcon 不可用，跳过系统通知: {title}",
        "notification_sent": "已发送系统通知: {title} - {msg}",

        # ---- 表格表头 ----
        "col_id": "ID",
        "col_source": "源文本",
        "col_target": "译文",
        "col_lang_pair": "语言对",
        "col_domain": "领域",
        "col_usage_count": "使用次数",
        "col_score": "评分",
        "col_term": "术语",
        "col_description": "描述",

        # ---- 界面语言选择 ----
        "ui_language": "界面语言:",
        "lang_chinese": "中文",
        "lang_english": "English",
    },
    "en": {
        # ---- Main window title and groups ----
        "app_title": "BabelDOC PDF Translation Tool",
        "group_model_config": "Model Configuration",
        "group_translation_settings": "Translation Settings",
        "group_file_processing": "File Processing",
        "group_advanced_features": "Advanced Features",
        "group_progress_log": "Progress & Log",

        # ---- Model configuration ----
        "provider": "Provider:",
        "select_model": "Select Model:",
        "api_key": "API Key:",
        "base_url": "Base URL:",
        "context": "Context:",
        "add_model_tooltip": "Add current configuration as custom model",
        "del_model_tooltip": "Delete selected custom model",
        "verify": "Verify",
        "verifying": "Verifying...",
        "api_key_placeholder": "Enter your API Key...",
        "base_url_placeholder": "https://api.example.com/v1",
        "context_placeholder": "1M/128K/64K",
        "context_tooltip": "Auto-filled for preset models, manually enter for custom models\nFormat: 1M / 128K / 64K etc.",
        "show_api_key": "👁",
        "hide_api_key": "🙈",

        # ---- Translation settings ----
        "source_language": "Source:",
        "target_language": "Target:",
        "pages": "Pages:",
        "pages_placeholder": "Empty=all, e.g.: 1-10,15",
        "dual_language": "Dual",
        "mono_translation": "Mono",
        "skip_references": "Skip Refs",
        "skip_references_tooltip": "Skip translation of References section, keep original.",
        "auto_open_output": "Auto-open Output Dir",
        "auto_open_output_tooltip": "Automatically open output folder when translation completes.",

        # ---- File processing ----
        "drag_drop_pdf": "📄 Drag & drop PDF file here",
        "browse": "Browse...",
        "select_output_dir": "Select Output Dir...",
        "default_output_dir": "Default: same as input file",
        "output_will_create": "Output: will be created automatically",
        "qps": "QPS:",
        "smart_concurrency": "Smart",
        "smart_concurrency_tooltip": "When enabled, dynamically adjusts concurrency based on model performance\nWhen disabled, manually set QPS value",
        "term": "Terms:",
        "term_off": "Off (skip term replacement)",
        "term_auto": "Auto-detect domain",
        "term_tooltip": "Enabling term replacement will approximately double processing time.\nOff = no term preprocessing\nAuto = scan first few pages to detect domain\nSelect domain = load corresponding glossary",

        # ---- Advanced features ----
        "cost": "Cost:",
        "cost_not_estimated": "Not estimated",
        "estimate": "Estimate",
        "compare": "Compare",
        "report": "Report",
        "multi_engine": "Multi-Eng:",
        "multi_engine_label": "Multi-Eng",
        "multi_engine_tooltip": "Use multiple models simultaneously, select best result",
        "strategy": "Strategy:",
        "comparison_model": "Comparison Model:",
        "adaptive": "🧠:",
        "adaptive_label": "Adaptive",
        "adaptive_tooltip": "Learn translation style from user feedback, improves over time",
        "rules": "Rules",
        "stats": "Stats",
        "learned_rules": "Learned: {count} rules",
        "learned_rules_0": "Learned: 0 rules",
        "ocr": "📷:",
        "ocr_label": "OCR",
        "ocr_tooltip": "Enable OCR for scanned document translation.\nCorresponds to BabelDOC param: config.ocr_workaround = True\nUses PaddleOCR/Tesseract for scanned PDF recognition",
        "vision_model": "Model:",
        "ocr_model_tooltip": "Select vision model for OCR.\nGLM-4.6V: Enhanced visual reasoning with tool calling\nGLM-4.1V: Lightweight visual reasoning for high concurrency\nKimi Vision: Image understanding support",
        "detect_scanned": "Detect Scanned",
        "ocr_enabled": "Enabled",
        "ocr_disabled": "Disabled",
        "image_table_info": "Images/tables are auto-handled by BabelDOC layout\nDo NOT convert PDF to images before translation\nComplex diagrams recommended to use vision models",
        "smart_mode_enabled": "[Smart] Smart mode enabled, auto-optimizing concurrency",
        "qps_tip": "[Tip] Free models: 1-3, commercial/local: up to 50",
        "qps_tooltip": "Requests per second limit. Higher = faster but may trigger API rate limits.\nSuggested values:\n  DeepSeek-V4: 20-50 (unlimited)\n  DeepSeek-Flash: 20-50\n  GLM-5:      10-25 (enterprise) / 3-10 (free)\n  Kimi-K3:    10-20\n  GPT-5:      5-15 (watch RPM limits)\n  GPT-4o:     3-10 (strict RPM)\n  Qwen3-Max:  20-50 (high concurrency)\n  LongCat-2.5: 20-50\n  Free/limited: 1-5\n  Local deploy: 50\n  Smart mode: auto-adjust",

        # ---- Progress & Log ----
        "stage": "Stage:",
        "waiting_start": "Waiting",
        "token": "Token:",
        "time": "Time:",
        "ready": "Ready",
        "preparing": "Preparing...",
        "preparing_translation": "Preparing translation...",

        # ---- Button bar ----
        "start_translation": "▶ Start Translation",
        "cancel": "Cancel",
        "output": "📁 Output",
        "quality_check": "Quality",
        "quality_check_tooltip": "Translation memory, glossary, QA checks",
        "save_config": "Save Config",

        # ---- Status messages ----
        "init_translator": "Initializing translator...",
        "init": "Initializing translator...",
        "translation_started": "[Info] Translation task started",
        "doc_pages": "[Info] Document pages: {count}",
        "doc_domain": "[Tag] Document domain: {domain}",
        "loaded_terms": "[Terms] Loaded {count} domain terms",
        "translating": "Translating",
        "completed": "Completed",
        "error": "Error",
        "cancelling": "Cancelling translation...",

        # ---- Completion/Error messages ----
        "translation_success": "[Success] Translation complete!",
        "total_time": "[Stats] Total time: {time}s",
        "total_tokens": "[Stats] Tokens: {tokens}",
        "output_file": "[Stats] Output: {path}",
        "total_cost": "[Cost] ¥{cost}",
        "cache_hit": "[Cache] Cache hits: {hits}/{total} ({rate}%)",
        "translation_failed": "[Error] {msg}",
        "network_error": "[Error] Network issue: {reason}. Paused, waiting for recovery...",
        "network_resumed": "[Success] Network recovered, continuing translation",
        "watchdog_timeout": "[Error] Translation task timeout (300s no response), safe stop...",
        "retry_warning": "[Warning] Rate limit/timeout detected, retry #{n} (waiting {delay}s): {error}",
        "term_replaced": "[Terms] Applied {count} term replacements",

        # ---- Message box titles and content ----
        "msg_select_pdf": "Please select a PDF file",
        "msg_input_api_key": "Please enter API Key",
        "msg_input_base_url": "Please enter Base URL",
        "msg_input_model_name": "Please enter model name",
        "msg_select_pdf_drag": "Please drag in a PDF file",
        "msg_format_error": "Format Error",
        "msg_tip": "Tip",
        "msg_confirm": "Confirm Delete",
        "msg_confirm_delete": "Are you sure you want to delete custom model '{name}'?",
        "msg_only_custom": "Can only delete custom models",
        "msg_add_success": "Success",
        "msg_custom_added": "Custom model '{name}' has been added",
        "msg_fill_base_url": "Please fill in Base URL and model name first",
        "msg_add_custom_model": "Add Custom Model",
        "msg_input_model_display": "Enter model display name:",
        "msg_verification_success": "Verification Success",
        "msg_api_connected": "API connection successful!\n\nTest translation: \"Hello, world!\"\nResult: \"{result}\"",
        "msg_verification_failed": "Verification Failed",
        "msg_api_failed": "API connection failed:\n\n{error}",
        "msg_timeout": "Timeout",
        "msg_timeout_msg": "Translation task unresponsive for too long, auto-stopped.\nPlease check network connection or lower QPS settings and retry.",
        "msg_network_error": "Network Error - Translation Paused",
        "msg_network_error_detail": "Network connection issue detected, translation auto-paused.\n\nReason: {reason}\n\nTranslation will auto-continue when network recovers.",
        "msg_save_success": "Success",
        "msg_config_saved": "Configuration saved to:\n{path}",
        "msg_save_failed": "Save Failed",
        "msg_translation_complete": "Complete",
        "msg_translation_done": "Translation complete!\n\nOutput file: {path}",
        "msg_translation_failed": "Translation Failed",
        "msg_auto_open_disabled": "Auto-open output directory is disabled.\nPlease enable it in settings and try again.",
        "msg_no_output_dir": "No output directory yet, please select an input file first",
        "msg_explorer_error": "File Explorer (explorer.exe) not found",
        "msg_permission_error": "Permission denied, cannot open directory",
        "msg_open_dir_error": "Failed to open directory:\n{error}",
        "msg_error": "Error",
        "msg_scanned_detected": "Scanned Document Detected",
        "msg_scanned_detail": "This PDF appears to be a scanned document.\n\nRecommendations:\n1. Ensure OCR is enabled\n2. Use a vision-capable model (e.g., GLM-4.6V)\n3. Translation quality may be affected",
        "msg_text_pdf": "Text PDF",
        "msg_text_pdf_detail": "This PDF is text-based, ready for direct translation.",
        "msg_scanned_status": "[Warning] Scanned",
        "msg_text_status": "[Success] Text-based",
        "msg_scanned_warning": "Scanned Document Detection",
        "msg_cost_estimate": "Cost Estimate",
        "msg_model_cost_comparison": "Model Cost Comparison",
        "msg_cost_report": "Cost Report",
        "msg_no_records": "No translation records",
        "msg_export_report": "Export Report",
        "msg_export_json": "Export JSON report?",
        "msg_export_success": "Export Success",
        "msg_export_saved": "Report saved to: {path}",
        "msg_adaptive_rules": "Adaptive Rules",
        "msg_no_rules": "No rules learned yet",
        "msg_learning_stats": "Learning Statistics",
        "msg_import_glossary": "Import Glossary",
        "msg_import_complete": "Import Complete",
        "msg_import_success": "Successfully imported {count} terms!\nDomain: {domain}\nView in 'Quality' → 'Glossary' tab.",
        "msg_import_failed": "Import Failed",
        "msg_estimate_failed": "Estimate Failed",
        "msg_select_file_first": "Please select a PDF file first",
        "msg_completion_title": "BabelDOC Translation Complete",
        "msg_completion_msg": "File: {filename}\nTime: {time}s | Tokens: {tokens}",
        "msg_failure_title": "BabelDOC Translation Failed",
        "msg_failure_msg": "Error: {error}",

        # ---- Quality dialog ----
        "quality_dialog_title": "Translation Quality & Memory Management",
        "tab_translation_memory": "Translation Memory",
        "tab_glossary": "Glossary",
        "tab_qa_scoring": "QA Check & Scoring",
        "tab_statistics": "Statistics",
        "close": "Close",
        "search_tm_placeholder": "Search source or target text...",
        "search_glossary_placeholder": "Search terms...",
        "language_label": "Language:",
        "add": "Add",
        "import_btn": "Import",
        "export_btn": "Export",
        "clear": "Clear",
        "add_term": "Add Term",
        "confirm_clear": "Confirm Clear",
        "confirm_clear_msg": "Are you sure you want to clear all translation memory? This cannot be undone.",
        "import_tm_title": "Import Translation Memory",
        "import_tm_filter": "JSON Files (*.json);;CSV Files (*.csv);;TMX Files (*.tmx);;All Files (*)",
        "import_done": "Import Complete",
        "import_tm_result": "Successfully imported {count} TM entries",
        "export_tm_title": "Export Translation Memory",
        "export_done": "Export Complete",
        "export_tm_result": "Exported to: {path}",
        "success": "Success",
        "failed": "Failed",
        "tm_added": "Translation memory entry added",
        "tm_add_failed": "Add failed, please check input",
        "term_added": "Term added",
        "term_add_failed": "Add failed",
        "import_glossary_title": "Import Glossary",
        "import_glossary_filter": "CSV Files (*.csv);;JSON Files (*.json);;TBX Files (*.tbx);;All Files (*)",
        "import_glossary_result": "Successfully imported {count} terms",
        "export_glossary_title": "Export Glossary",

        # ---- QA check ----
        "qa_rules_group": "QA Check Rules",
        "qa_empty_translation": "Check empty translations (source has content but target is empty)",
        "qa_length_anomaly": "Check abnormal target length (too long or too short)",
        "qa_number_consistency": "Check number consistency in translation",
        "qa_punctuation": "Check punctuation consistency",
        "qa_format_tags": "Check HTML/format tag consistency",
        "qa_repeated_words": "Check repeated words in translation",
        "qa_untranslated": "Detect potentially untranslated content",
        "qa_space_consistency": "Check leading/trailing space consistency",
        "qa_test_group": "Quick Test",
        "source_text": "Source:",
        "target_text": "Target:",
        "source_text_placeholder": "Enter source text...",
        "target_text_placeholder": "Enter target text...",
        "run_qa_check": "Run QA Check",
        "qa_no_issues": '[Success] No quality issues found',
        "qa_issues_found": "Issues found:",

        # ---- Statistics ----
        "tm_stats_group": "Translation Memory Statistics",
        "glossary_stats_group": "Glossary Statistics",
        "total_entries": "Total entries: {count}",
        "total_usage": "Total usage: {count}",
        "by_language": "Language pairs: {langs}",
        "by_domain": "Domains: {domains}",
        "total_terms": "Total terms: {count}",

        # ---- Add TM/Glossary dialog ----
        "add_tm_title": "Add Translation Memory",
        "source_text_label": "Source Text:",
        "target_text_label": "Target Text:",
        "source_lang_label": "Source Language:",
        "target_lang_label": "Target Language:",
        "domain_label": "Domain:",
        "domain_placeholder": "Domain (e.g., Medical, Legal, IT)",
        "ok": "OK",
        "cancel_btn": "Cancel",
        "add_glossary_title": "Add Term",
        "term_label": "Term:",
        "translation_label": "Translation:",
        "description_label": "Description:",
        "description_placeholder": "Description (optional)",
        "case_sensitive": "Case Sensitive",

        # ---- System notification ----
        "tray_tooltip": "BabelDOC Translation Tool",
        "tray_unavailable": "System tray unavailable, skipping QSystemTrayIcon creation",
        "window_active_skip": "Window is active, skipping system notification: {title}",
        "notification_failed": "QSystemTrayIcon unavailable, skipping system notification: {title}",
        "notification_sent": "System notification sent: {title} - {msg}",

        # ---- Table headers ----
        "col_id": "ID",
        "col_source": "Source Text",
        "col_target": "Target Text",
        "col_lang_pair": "Lang Pair",
        "col_domain": "Domain",
        "col_usage_count": "Usage Count",
        "col_score": "Score",
        "col_term": "Term",
        "col_description": "Description",

        # ---- UI Language selection ----
        "ui_language": "UI Language:",
        "lang_chinese": "中文",
        "lang_english": "English",
    },
}


class LanguageManager:
    """语言管理器 - 管理界面语言切换"""

    _instance: Optional["LanguageManager"] = None
    _current_language: Language = Language.CHINESE
    _observers: list = []

    def __new__(cls) -> "LanguageManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._observers = []
        return cls._instance

    @property
    def current_language(self) -> Language:
        return self._current_language

    def set_language(self, language: Language) -> None:
        """切换语言并通知所有观察者"""
        self._current_language = language
        self._save_language_config()
        for callback in self._observers:
            try:
                callback()
            except Exception:
                pass

    def add_observer(self, callback) -> None:
        """添加语言变化观察者"""
        if callback not in self._observers:
            self._observers.append(callback)

    def remove_observer(self, callback) -> None:
        """移除观察者"""
        if callback in self._observers:
            self._observers.remove(callback)

    def tr(self, key: str, **kwargs) -> str:
        """获取当前语言的翻译文本

        Args:
            key: 翻译键名
            **kwargs: 格式化参数

        Returns:
            翻译后的文本，如果未找到则返回键名本身
        """
        lang_code = self._current_language.value
        text = TRANSLATIONS.get(lang_code, {}).get(key, key)
        if kwargs:
            try:
                text = text.format(**kwargs)
            except (KeyError, IndexError):
                pass
        return text

    def _save_language_config(self) -> None:
        """保存语言配置到文件"""
        try:
            config = {"language": self._current_language.value}
            with open(LANGUAGE_CONFIG_PATH, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False)
        except Exception:
            pass

    def load_language_config(self) -> None:
        """从文件加载语言配置"""
        try:
            if LANGUAGE_CONFIG_PATH.exists():
                with open(LANGUAGE_CONFIG_PATH, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                lang_code = config.get("language", "zh")
                self._current_language = Language(lang_code)
        except Exception:
            self._current_language = Language.CHINESE


def get_language_manager() -> LanguageManager:
    """获取语言管理器实例（单例）"""
    return LanguageManager()


def tr(key: str, **kwargs) -> str:
    """快捷翻译函数

    Args:
        key: 翻译键名
        **kwargs: 格式化参数

    Returns:
        翻译后的文本
    """
    return get_language_manager().tr(key, **kwargs)
