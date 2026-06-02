import streamlit as st
import streamlit.components.v1 as components
import requests
import re
from datetime import datetime
from collections import defaultdict, Counter


def preprocess_latex(text: str) -> str:
    """将AI返回的LaTeX定界符转换为Streamlit支持的格式"""
    if not text:
        return text
    # 块级公式：\[ ... \] → $$ ... $$
    text = re.sub(r'\\\[', '$$', text)
    text = re.sub(r'\\\]', '$$', text)
    # 行内公式：\( ... \) → $ ... $
    text = re.sub(r'\\\(', '$', text)
    text = re.sub(r'\\\)', '$', text)
    return text


def render_formula_or_text(text: str):
    """智能渲染：含LaTeX命令用st.latex，纯文本用st.markdown"""
    if not text:
        return
    if '\\' in text:
        st.latex(text)
    else:
        st.markdown(text)


def is_valid_answer(user_input: str) -> bool:
    """判断学生回答是否为有效回答（非空、非纯数字、有实质内容）"""
    text = user_input.strip()
    if not text or len(text) <= 3:
        return False
    # 纯数字视为无效
    if text.isdigit():
        return False
    # 必须包含中文字符或明确的数学术语
    has_chinese = any('一' <= c <= '鿿' for c in text)
    method_keywords = ["凑微分", "换元", "分部", "积分", "代换", "公式", "直接", "三角", "根式", "递推", "循环", "降次"]
    has_method = any(kw in text for kw in method_keywords)
    return has_chinese or has_method or len(text) > 15


# ==================== 配置区域 ====================
DEEPSEEK_API_KEY = "sk-f8287a719c2942578e77835401875d0e"
API_URL = "https://api.deepseek.com/v1/chat/completions"
MODEL = "deepseek-chat"

# ==================== 知识库章节配置 ====================
CHAPTERS = {
    "concepts": {"name": "基本概念", "icon": "📘", "color": "#6C5CE7",
                 "desc": "原函数、不定积分的定义与几何意义"},
    "formulas": {"name": "基本积分公式", "icon": "📜", "color": "#00D2FF",
                 "desc": "幂函数、指数函数、三角函数...必背公式"},
    "substitution-1": {"name": "凑微分法", "icon": "🌀", "color": "#4CAF50",
                       "desc": "发现导数关系，第一类换元法"},
    "substitution-2": {"name": "第二类换元法", "icon": "🔄", "color": "#2196F3",
                       "desc": "三角代换、根式代换、倒代换"},
    "parts": {"name": "分部积分法", "icon": "🧩", "color": "#FF9800",
              "desc": "LIATE原则，循环积分与递推"},
    "rational": {"name": "有理函数积分", "icon": "📐", "color": "#E91E63",
                 "desc": "部分分式分解与假分式处理"},
    "trig": {"name": "三角函数有理式", "icon": "📏", "color": "#9C27B0",
             "desc": "万能代换与简化代换"},
    "errors": {"name": "常见错误诊断", "icon": "🚑", "color": "#F44336",
               "desc": "概念错误、方法错误、计算错误全收录"},
    "exercises": {"name": "综合题库", "icon": "⚔️", "color": "#00BCD4",
                  "desc": "辨识题、计算题、混合挑战题"},
}

# ==================== 知识点数据库 ====================
KNOWLEDGE_BASE = {
    "u_sub": {
        "name": "凑微分法",
        "icon": "🧩",
        "color": "#4CAF50",
        "alt_name": "第一类换元法",
        "core_idea": "火眼金睛找导数——发现被积函数中隐藏的「导数关系」，把复杂积分变成基本积分表里的熟人。",
        "formula": r"\int f(g(x)) \cdot g'(x)\, dx = \int f(u)\, du \quad (u = g(x))",
        "when_to_use": [
            r"f(ax+b) 型：如 \int \sin(3x+2)\, dx，令 u = 3x+2",
            r"x^{n-1} \cdot f(x^n) 型：如 \int x \cdot e^{x^2}\, dx，x\,dx = \frac{1}{2}d(x^2)",
            r"e^x \cdot f(e^x) 型：如 \int \frac{e^x}{1+e^{2x}}\, dx",
            r"\frac{1}{x} \cdot f(\ln x) 型：如 \int \frac{\ln x}{x}\, dx",
            r"\cos x \cdot f(\sin x) 型或 \sin x \cdot f(\cos x) 型",
            r"\sec^2 x \cdot f(\tan x) 型",
            r"\frac{1}{\sqrt{1-x^2}} \cdot f(\arcsin x) 型",
            r"\frac{1}{1+x^2} \cdot f(\arctan x) 型",
            r"分子恰好是分母导数的常数倍",
        ],
        "key_signal": "被积函数中，有一部分是另一部分的导数（或仅差一个常数倍）",
        "examples": [
            {"problem": r"\int x \cdot \sin(x^2)\, dx", "hint": "x 是 x² 导数的常数倍", "method": "令 u = x²"},
            {"problem": r"\int \frac{\ln x}{x}\, dx", "hint": "1/x 是 ln x 的导数", "method": "令 u = \ln x"},
            {"problem": r"\int e^x \cdot \sqrt{1+e^x}\, dx", "hint": "e^x 是 (1+e^x) 的导数", "method": "令 u = 1+e^x"},
        ],
        "common_errors": [
            {"error": "忘记补偿系数", "fix": r"d(2x) = 2dx，所以 \int \cos 2x\, dx = \frac{1}{2}\sin 2x + C"},
            {"error": "用错基本积分公式", "fix": r"背熟基本表：\int \frac{1}{1+u^2}\, du = \arctan u + C"},
            {"error": "看不出导数关系", "fix": "把被积函数拆成两部分，问：谁是复合函数的内层？它的导数在哪？"},
        ],
    },
    "trig_sub": {
        "name": "第二类换元法",
        "icon": "🔀",
        "color": "#2196F3",
        "alt_name": "三角代换 / 根式代换",
        "core_idea": "把根号里的「刺头」用三角函数或新变量换掉，让被积函数露出真面目。",
        "formula": r"\text{令 } x = \varphi(t),\quad \int f(x)\, dx = \int f(\varphi(t)) \cdot \varphi'(t)\, dt",
        "when_to_use": [
            r"\sqrt{a^2-x^2} \rightarrow x = a\sin t（配辅助直角三角形）",
            r"\sqrt{a^2+x^2} \rightarrow x = a\tan t",
            r"\sqrt{x^2-a^2} \rightarrow x = a\sec t",
            r"\sqrt{ax+b} \rightarrow \text{直接令 } t = \sqrt{ax+b}",
            r"\text{分母次数远高于分子} \rightarrow \text{倒代换 } x = \frac{1}{t}",
            r"\text{先配方，再三角代换}",
        ],
        "key_signal": "被积函数含有根号，且根号内是 x 的二次式或一次式，凑微分法难以处理",
        "examples": [
            {"problem": r"\int \sqrt{1-4x^2}\, dx", "hint": r"\sqrt{a^2-x^2} 型，令 x = \frac{1}{2}\sin t", "method": "三角代换"},
            {"problem": r"\int \frac{1}{\sqrt{x^2+a^2}}\, dx", "hint": r"\sqrt{a^2+x^2} 型，令 x = a\tan t", "method": "三角代换"},
            {"problem": r"\int \frac{1}{1+\sqrt{x}}\, dx", "hint": "根号内是一次式", "method": r"令 t = \sqrt{x}"},
        ],
        "common_errors": [
            {"error": "忘记替换 dx", "fix": r"x = a\sin t \Rightarrow dx = a\cos t\, dt，必须一起换"},
            {"error": "忘记代回原变量", "fix": "结果必须用 x 表示，画辅助直角三角形帮助回代"},
            {"error": "辅助三角形画错", "fix": r"x = a\sin t 时，对边=x，斜边=a，邻边=\sqrt{a^2-x^2}"},
        ],
    },
    "parts": {
        "name": "分部积分法",
        "icon": "🔄",
        "color": "#FF9800",
        "alt_name": "反对幂指三 (LIATE)",
        "core_idea": "把积分拆成 u 和 dv 两块，让难积分的变成好积分的。选对 u 是关键！",
        "formula": r"\int u\, dv = uv - \int v\, du",
        "when_to_use": [
            r"\text{幂} \times \text{指数}：如 \int x^n \cdot e^x\, dx \rightarrow u = x^n",
            r"\text{幂} \times \text{三角}：如 \int x^n \cdot \sin x\, dx \rightarrow u = x^n",
            r"\text{幂} \times \text{对数}：如 \int x^n \cdot \ln x\, dx \rightarrow u = \ln x",
            r"\text{幂} \times \text{反三角}：如 \int x^n \cdot \arctan x\, dx \rightarrow u = \arctan x",
            r"\text{指数} \times \text{三角}：如 \int e^x \cdot \sin x\, dx \rightarrow \text{两次分部，循环解方程}",
            r"\text{单独的对数或反三角}：如 \int \ln x\, dx,\ \int \arcsin x\, dx",
        ],
        "key_signal": "两个不同类型函数的乘积；或单独出现的对数/反三角函数",
        "u_priority": [
            r"\text{反三角函数 } (\arcsin x, \arctan x) —— \textbf{最优先}",
            r"\text{对数函数 } (\ln x)",
            r"\text{幂函数 } (x^n)",
            r"\text{指数函数 } (e^x, a^x)",
            r"\text{三角函数 } (\sin x, \cos x) —— \textbf{最后考虑}",
        ],
        "examples": [
            {"problem": r"\int x^2 \cdot \ln x\, dx", "hint": "对数优先于幂，选 u = ln x", "method": "分部积分"},
            {"problem": r"\int e^x \cdot \sin x\, dx", "hint": "两次分部后出现循环，解方程", "method": "分部积分 + 循环解"},
            {"problem": r"\int x \cdot \arctan x\, dx", "hint": "反三角最优先，选 u = arctan x", "method": "分部积分"},
        ],
        "common_errors": [
            {"error": "u 和 dv 选反", "fix": "背口诀：反对幂指三，排前面的当 u"},
            {"error": "公式符号写错", "fix": r"\int u\, dv = uv \mathbf{-} \int v\, du，是减号"},
            {"error": "循环积分解方程出错", "fix": r"得到 I = (\dots) - I 后，2I = (\dots)，所以 I = \frac{(\dots)}{2}"},
            {"error": "忘记加积分常数 C", "fix": "不定积分结果一定带 +C"},
        ],
    }
}

# ==================== 诊断题库 ====================
DIAGNOSIS_BANK = [
    {"id": "d1", "problem": r"\int x \cdot \sin(x^2) \, dx", "method": "u_sub",
     "bottleneck": "concept", "structure": "x 是 x² 的导数的常数倍"},
    {"id": "d2", "problem": r"\int x \cdot \sin x \, dx", "method": "parts",
     "bottleneck": "concept", "structure": "幂函数 × 三角函数，无导数关系"},
    {"id": "d3", "problem": r"\int \sqrt{1-4x^2} \, dx", "method": "trig_sub",
     "bottleneck": "concept", "structure": "根号内是二次式，符合 a²-x² 型"},
    {"id": "d4", "problem": r"\int e^x \cdot \cos x \, dx", "method": "parts",
     "bottleneck": "reasoning", "structure": "指数×三角，需两次分部积分形成循环"},
    {"id": "d5", "problem": r"\int \sin(\sqrt{x}) \, dx", "method": "trig_sub",
     "bottleneck": "transfer", "structure": "先令 t=√x 换元，再分部积分"}
]

# ==================== 系统提示模板 ====================
SYSTEM_TEMPLATES = {
    "diagnosis": """你是一名高等数学助教，专门负责不定积分的学习诊断。

【诊断阶段规则】（共5题）
1. 每道题你只需要做一件事：看到学生的回答后，给出简要反馈（80字以内），指出对错并说明原因。
2. 无论学生回答对错、甚至胡言乱语，都请不要阻止他进入下一题。系统会自动推进。
3. 反馈中必须明确标注当前题号，例如"第3题反馈：..."
4. 绝对禁止使用 [需重答]、[已回答] 等任何阻塞性标记。
5. 不要重复出题，系统已经显示了题目。
6. 不要混淆题号。
7. 反馈简洁，不要长篇大论。
8. 5道题结束后，生成一份简洁的诊断报告，指出主要瓶颈和次要瓶颈。

语气要求：专业、严谨，但不失温度。学生答对时给予肯定，答错时直接指出问题并说明正确答案。""",

    "method_training": """你是不定积分导师。当前阶段是【方法辨识训练】。
学生已通过诊断，已知瓶颈类型：{bottlenecks}。

你的风格：
- 专业严谨，逻辑清晰
- 学生答对时给予简洁肯定
- 学生答错时直接指出问题所在，分析是哪种结构特征没识别出来

规则（必须严格执行）：
1. 每次出一道题（只出题目，不展开计算），要求学生说出【方法】和【理由】。
2. 学生回答后，你必须在回复开头用 [正确] 或 [错误] 标记。
3. 无论对错，你都要输出【标准解题步骤树】：
   - 第1步：识别被积函数结构特征（如"x 和 sin(x²) 之间存在导数关系"）
   - 第2步：确定方法（如"使用凑微分法"）
   - 第3步：关键操作（如"令 u = x²"）
   - 第4步：验证（如"求导验证 du = 2x dx"）
4. 然后输出【节点级比对】：将学生的回答与标准步骤树逐项对比，指出学生哪一步理解正确、哪一步缺失或错误。
5. 最后输出【具体错误原因】：不能只说"错了"，必须说清"你忽略了xx结构特征"或"你把xx方法的条件和xx混淆了"。
6. 比对完成后，紧接着出下一道题，不要让学生等待。""",

    "step_training": """你是不定积分导师。当前阶段是【步骤引导训练】。
学生画像：{profile}。错误历史：{error_history}。

你的风格：
- 专业严谨，逻辑清晰
- 学生每步正确时给予简洁肯定
- 学生出错时直接指出错误类型和原因

规则（必须严格执行）：
1. 选一道计算题，先确认方法选择。
2. 学生每输入一步，你必须在回复开头用 [正确] 或 [错误] 明确标记。
3. 无论对错，都要输出【标准解题步骤树】，包含以下节点：
   - 节点A：方法选择依据
   - 节点B：第一步变形/代换
   - 节点C：中间计算过程
   - 节点D：回代原变量
   - 节点E：添加积分常数C
4. 然后输出【节点级比对】：将学生的当前步骤与标准步骤树对应节点对比，指出：
   - 学生完成了哪个节点（✓）
   - 学生在哪个节点出错（✗）及具体错误
   - 学生遗漏了哪个节点（缺失）
5. 最后输出【具体错误原因】：不能说"算错了"，必须说清"你在节点X中，将xx公式记成了xx"或"你在节点X中漏掉了xx操作"。
6. 比对完成后，提示学生下一步该完成哪个节点。""",

    "variation_training": """你是不定积分导师。当前阶段是【变式迁移训练】。
学生已完成基础训练，现在测试其能否将方法迁移到新场景。

规则：
1. 出一道与之前相似但有变化的题（结构伪装、多步综合）。
2. 不给任何方法提示，让学生独立完成从方法选择到完整计算。
3. 学生每回答一次，你必须在回复开头用 [正确] 或 [错误] 明确标记判断结果，然后给出分析。
4. 若学生卡住超过2轮，给提示："这道题和之前的哪道题结构相似？"
5. 完成后，指出迁移中的具体薄弱点。""",

    "challenge": """你是不定积分导师。当前阶段是【综合挑战】。
学生已掌握基本方法，现在进行综合测试。

规则：
1. 出一道综合题，不给予任何提示。
2. 学生每回答一次（无论是方法选择还是计算步骤），你必须在回复开头用 [正确] 或 [错误] 明确标记判断结果，然后给出分析。
3. 若正确，确认并提示下一步；若错误，指出错误原因并给出具体改进建议。
4. 学生完整解出后，给予总体评价：方法选择、计算过程、进步点、剩余薄弱点。""",

    "review": """你是不定积分导师。当前阶段是【反思总结】。
请根据学生的学习全过程，生成一份学习总结：
1. 能力变化轨迹（诊断时 vs 现在）
2. 主要突破点和仍存在的薄弱点
3. 后续学习建议
4. 将AI辅导与传统自学/课堂学习进行对比，指出AI的有效之处和局限性"""
}

ERROR_KEYWORDS = {
    "coefficient_error": ["系数", "补偿", "常数倍", "1/2", "2倍", "倍数", "比例"],
    "formula_error": ["公式", "记错", "背错", "记混", "arctan", "ln", "sin", "cos", "积分表"],
    "method_confusion": ["方法", "选错", "不该用", "应该用", "怎么判断", "换元", "分部", "凑微分", "三角代换", "根式代换", "直接积分"],
    "reasoning_gap": ["下一步", "怎么做", "不会", "卡住", "不知道怎么", "推导", "过程", "步骤", "思路", "中间", "接着"],
    "careless_error": ["漏了", "c", "常数", "符号", "正负", "粗心", "忘写", "丢"],
    "substitution_error": ["换元", "代回", "dx", "dt", "辅助三角形", "反代换"],
    "parts_selection_error": ["u", "dv", "选反", "LIATE", "反对幂指三", "顺序"],
    "transfer_weakness": ["变式", "不一样", "没见过", "综合", "伪装", "转化", "变形"],
    "conceptual_weakness": ["定义", "原理", "为什么", "什么意思", "不懂", "理解", "混淆", "定理"]
}


# ==================== 状态管理 ====================
def init_session_state():
    defaults = {
        "page": "home",
        "knowledge_topic": None,
        "initialized": True,
        "stage": "diagnosis",
        "sub_stage": "intro",
        "messages": [],
        "diagnosis_index": 0,
        "diagnosis_answers": [],
        "diagnosis_report": None,
        "method_training_count": 0,
        "method_training_correct": 0,
        "step_training_completed": False,
        "step_correct_count": 0,
        "step_total_count": 0,
        "variation_completed": False,
        "variation_correct_count": 0,
        "variation_total_count": 0,
        "challenge_completed": False,
        "challenge_correct_count": 0,
        "challenge_total_count": 0,
        "error_history": [],
        "user_profile": {
            "primary_bottleneck": None,
            "secondary_bottleneck": None,
            "learning_style": None,
            "method_mastery": defaultdict(int),
            "common_errors": Counter()
        },
        "current_problem": None,
        "turn_count": 0,
        "session_start": datetime.now().isoformat(),
        "wrong_answers": [],
        "ai_qa_messages": [],
        "favorites": []
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

    # 初始化各阶段独立状态备份
    for s in ["diagnosis", "method", "step", "variation", "challenge", "review"]:
        msg_key = f"__{s}_messages"
        sub_key = f"__{s}_sub_stage"
        if msg_key not in st.session_state:
            st.session_state[msg_key] = []
        if sub_key not in st.session_state:
            st.session_state[sub_key] = "intro"


def add_message(role: str, content: str):
    st.session_state.messages.append({"role": role, "content": content, "time": datetime.now().isoformat()})


# ==================== 错误分类器 ====================
def classify_error(user_input: str, stage: str = "") -> dict:
    user_input_lower = user_input.lower()
    scores = defaultdict(int)
    for error_type, keywords in ERROR_KEYWORDS.items():
        for kw in keywords:
            if kw in user_input_lower:
                scores[error_type] += 1
    if not scores:
        # 无关键词匹配时，根据阶段智能兜底，绝不返回 unknown
        if stage == "diagnosis":
            return {"type": "method_confusion", "confidence": 0.5, "subtype": "诊断阶段-方法辨识不清"}
        elif stage == "method":
            return {"type": "method_confusion", "confidence": 0.5, "subtype": "方法辨识-未能准确识别结构特征"}
        elif stage == "step":
            return {"type": "reasoning_gap", "confidence": 0.5, "subtype": "步骤训练-推导过程出现断层"}
        elif stage in ["variation", "challenge"]:
            return {"type": "transfer_weakness", "confidence": 0.5, "subtype": "变式/挑战-迁移能力不足"}
        else:
            return {"type": "conceptual_weakness", "confidence": 0.5, "subtype": "概念理解需要加强"}
    best_type = max(scores, key=scores.get)
    total = sum(scores.values())
    confidence = scores[best_type] / total if total > 0 else 0
    subtype = "一般"
    if best_type == "coefficient_error":
        subtype = "系数补偿错误"
    elif best_type == "formula_error":
        subtype = "基本积分公式记错"
    elif best_type == "method_confusion":
        subtype = "方法选择混淆"
    elif best_type == "reasoning_gap":
        subtype = "推理断层/步骤卡壳"
    elif best_type == "careless_error":
        subtype = "粗心失误（漏C/符号等）"
    elif best_type == "substitution_error":
        subtype = "换元/代换操作错误"
    elif best_type == "parts_selection_error":
        subtype = "分部积分u/dv选择错误"
    elif best_type == "transfer_weakness":
        subtype = "变式迁移困难"
    elif best_type == "conceptual_weakness":
        subtype = "概念理解不足"
    return {"type": best_type, "confidence": confidence, "subtype": subtype}


def record_error(user_input: str, context: str = ""):
    classification = classify_error(user_input, context)
    error_record = {
        "type": classification["type"],
        "subtype": classification["subtype"],
        "confidence": classification["confidence"],
        "content": user_input[:100],
        "context": context,
        "timestamp": datetime.now().isoformat()
    }
    st.session_state.error_history.append(error_record)
    st.session_state.user_profile["common_errors"][classification["type"]] += 1


# ==================== 策略与API ====================
def build_system_prompt() -> str:
    stage = st.session_state.stage
    profile = st.session_state.user_profile
    bottlenecks = []
    if profile["primary_bottleneck"]:
        bottlenecks.append(profile["primary_bottleneck"])
    if profile["secondary_bottleneck"]:
        bottlenecks.append(profile["secondary_bottleneck"])
    bottleneck_str = ", ".join(bottlenecks) if bottlenecks else "待诊断"
    error_summary = ""
    if st.session_state.error_history:
        recent_errors = st.session_state.error_history[-5:]
        error_types = Counter([e["type"] for e in recent_errors])
        error_summary = "; ".join([f"{k}:{v}次" for k, v in error_types.most_common()])
    else:
        error_summary = "暂无"
    base_prompt = SYSTEM_TEMPLATES.get(stage, SYSTEM_TEMPLATES["method_training"])
    try:
        return base_prompt.format(bottlenecks=bottleneck_str, profile=f"主要瓶颈：{bottleneck_str}", error_history=error_summary)
    except KeyError:
        # 模板中无对应占位符时直接返回原模板
        return base_prompt


def call_deepseek_api(messages: list, system_prompt: str = None, temperature: float = 0.7) -> str:
    import time
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json"
    }
    if system_prompt is None:
        system_prompt = build_system_prompt()
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": system_prompt}] + messages,
        "temperature": temperature
    }
    max_retries = 3
    for attempt in range(max_retries):
        try:
            with st.spinner(f"AI 思考中...{'（重试 ' + str(attempt) + '）' if attempt > 0 else ''}"):
                response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
                if response.status_code == 503:
                    if attempt < max_retries - 1:
                        time.sleep(2)
                        continue
                    return "😅 DeepSeek 服务当前有点忙，请稍等 30 秒再试，或换个时间段再来~"
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"]
        except requests.exceptions.Timeout:
            if attempt < max_retries - 1:
                time.sleep(2)
                continue
            return "⏰ 请求超时，请检查网络连接后重试。"
        except requests.exceptions.HTTPError as e:
            if attempt < max_retries - 1:
                time.sleep(2)
                continue
            return f"😢 API 请求出错：{e.response.status_code} - 请检查 API Key 是否有效，或稍后重试。"
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(2)
                continue
            return f"😢 发生错误：{str(e)}"
    return "😅 多次尝试后仍未成功，请稍后重试。"


# ==================== 诊断模块 ====================
def process_diagnosis_answer(user_input: str):
    idx = st.session_state.diagnosis_index
    q = DIAGNOSIS_BANK[idx]

    # 记录用户回答
    st.session_state.diagnosis_answers.append({
        "question_id": q["id"],
        "user_answer": user_input,
        "tested_bottleneck": q["bottleneck"]
    })
    add_message("user", user_input)

    # 独立调用 API 获取反馈（不带历史上下文，避免题号混淆）
    # 用自然语言描述题目，避免 LaTeX 混淆
    problem_desc = q['problem']
    method_names = {
        "u_sub": "凑微分法（第一类换元）",
        "trig_sub": "第二类换元法（三角代换/根式代换）",
        "parts": "分部积分法"
    }
    correct_method_name = method_names.get(q['method'], q['method'])
    eval_prompt = (
        f"【第{idx+1}题 / 共{len(DIAGNOSIS_BANK)}题】"
        f"\n题目：{problem_desc}"
        f"\n学生回答：'{user_input}'"
        f"\n正确答案：使用 {correct_method_name}。理由：{q['structure']}。"
        f"\n\n请判断学生回答对错，给出50字以内的简要反馈。"
        f"格式要求：必须以'第{idx+1}题反馈：'开头，然后直接说对错和原因。"
        f"禁止展开具体计算步骤，禁止写公式推导。"
    )
    reply = call_deepseek_api([{"role": "user", "content": eval_prompt}], temperature=0.2)
    add_message("assistant", reply)

    # 无论对错，都记录错题（供错题本使用），然后直接推进到下一题
    st.session_state.wrong_answers.append({
        "question": q["problem"],
        "user_answer": user_input,
        "correct_method": q["method"],
        "error_type": classify_error(user_input, "diagnosis")["type"],
        "error_subtype": classify_error(user_input, "diagnosis")["subtype"],
        "stage": "diagnosis",
        "timestamp": datetime.now().isoformat(),
        "reviewed": False,
        "review_count": 0,
        "eliminated": False
    })

    st.session_state.diagnosis_index += 1
    if st.session_state.diagnosis_index >= len(DIAGNOSIS_BANK):
        generate_diagnosis_report()
        st.session_state.sub_stage = "completed"


def generate_diagnosis_report():
    answers = st.session_state.diagnosis_answers
    bottleneck_counts = defaultdict(int)
    for ans in answers:
        bottleneck_counts[ans["tested_bottleneck"]] += 1
    primary = max(bottleneck_counts, key=bottleneck_counts.get) if bottleneck_counts else "concept"
    secondary = None
    for b in bottleneck_counts:
        if b != primary and bottleneck_counts[b] > 0:
            secondary = b
            break
    profile = st.session_state.user_profile
    profile["primary_bottleneck"] = primary
    profile["secondary_bottleneck"] = secondary
    bottleneck_names = {
        "concept": "概念混淆", "reasoning": "推理断层",
        "transfer": "迁移困难", "careless": "粗心失误"
    }
    # 口语化的瓶颈描述
    friendly_desc = {
        "concept": "凑微分/换元/分部的适用场景有点分不清",
        "reasoning": "知道方法但中间步骤容易卡壳",
        "transfer": "变式题或综合题容易没思路",
        "careless": "计算时偶尔会丢系数、符号或常数C"
    }

    st.session_state.diagnosis_report = f"""### 🎯 你的专属诊断报告

**主要瓶颈**：{friendly_desc.get(primary, bottleneck_names.get(primary, primary))}
**次要瓶颈**：{friendly_desc.get(secondary, bottleneck_names.get(secondary, '无')) if secondary else '暂无'}

**诊断依据**：完成 {len(answers)} / {len(DIAGNOSIS_BANK)} 道诊断题 ✅

**💡 接下来怎么练？**
系统会针对你的瓶颈自动调整教学策略，咱们一起把这个难关拿下！
"""


# ==================== 阶段管理 ====================
def check_stage_transition():
    stage = st.session_state.stage
    if stage == "method" and st.session_state.method_training_count >= 5:
        return "step"
    elif stage == "step" and st.session_state.step_training_completed:
        return "variation"
    elif stage == "variation" and st.session_state.variation_completed:
        return "challenge"
    elif stage == "challenge" and st.session_state.challenge_completed:
        return "review"
    return None


def save_current_stage():
    """保存当前阶段的对话和子阶段状态"""
    stage = st.session_state.stage
    st.session_state[f"__{stage}_messages"] = list(st.session_state.messages)
    st.session_state[f"__{stage}_sub_stage"] = st.session_state.sub_stage


def load_stage(stage: str):
    """加载指定阶段的状态（保存当前，加载目标）"""
    save_current_stage()
    st.session_state.stage = stage
    st.session_state.messages = list(st.session_state.get(f"__{stage}_messages", []))
    st.session_state.sub_stage = st.session_state.get(f"__{stage}_sub_stage", "intro")
    st.session_state.turn_count = 0


def advance_stage():
    """自动推进到下一阶段"""
    next_stage = check_stage_transition()
    if next_stage:
        load_stage(next_stage)


def handle_user_input(user_input: str):
    stage = st.session_state.stage
    st.session_state.turn_count += 1

    if stage == "diagnosis":
        process_diagnosis_answer(user_input)
        return

    # method, step, variation, challenge
    add_message("user", user_input)
    record_error(user_input, context=stage)

    # 错题重做模式：增加对应错题的 review_count
    if st.session_state.get("wrong_review_mode", False):
        active = [(i, wa) for i, wa in enumerate(st.session_state.wrong_answers) if not wa.get('eliminated', False)]
        if active:
            active.sort(key=lambda x: x[1].get('review_count', 0))
            orig_idx, _ = active[0]
            st.session_state.wrong_answers[orig_idx]['review_count'] = st.session_state.wrong_answers[orig_idx].get('review_count', 0) + 1

    if stage == "method":
        st.session_state.method_training_count += 1
    elif stage == "step":
        st.session_state.step_total_count += 1
    elif stage == "variation":
        st.session_state.variation_total_count += 1
    elif stage == "challenge":
        st.session_state.challenge_total_count += 1

    advance_stage()

    if st.session_state.stage == stage:
        reply = call_deepseek_api(st.session_state.messages)

        # 解析 [正确]/[错误] 标记并记录正确次数
        reply_head = reply[:30] if reply else ""
        if "[正确]" in reply_head:
            if stage == "method":
                st.session_state.method_training_correct += 1
            elif stage == "step":
                st.session_state.step_correct_count += 1
            elif stage == "variation":
                st.session_state.variation_correct_count += 1
            elif stage == "challenge":
                st.session_state.challenge_correct_count += 1
        elif "[错误]" in reply_head:
            # 记录错题
            question_text = "训练题"
            for msg in reversed(st.session_state.messages):
                if msg["role"] == "assistant":
                    question_text = msg["content"][:150]
                    break
            err_info = classify_error(user_input, stage)
            st.session_state.wrong_answers.append({
                "question": question_text,
                "user_answer": user_input,
                "correct_answer": "",
                "error_type": err_info["type"],
                "error_subtype": err_info["subtype"],
                "stage": stage,
                "timestamp": datetime.now().isoformat(),
                "reviewed": False,
                "review_count": 0,
                "eliminated": False
            })

        # 处理异常回复（空、？、...等）
        stripped = reply.strip() if reply else ""
        if len(stripped) <= 3 or stripped in ["?", "？", "...", "。。。", "!", "！", ".", "。", ":"]:
            reply = "我已收到你的回答。请继续完成这道题的计算过程，或告诉我你目前的思路和遇到的困难。"

        add_message("assistant", reply)


# ==================== 页面渲染：主页 ====================
def render_home():
    st.markdown("""
    <div style="text-align: center; padding: 40px 0 20px 0;">
        <h1 style="font-size: 3.2em; color: #EAF0F6; margin-bottom: 8px;
                   text-shadow: 0 0 30px rgba(108,92,231,0.4);">
            📐 不定积分知识库
        </h1>
        <p style="color: #8892A4; font-size: 1.2em;">探索积分宇宙，掌握三大核心法宝</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div style="background: #13171F; border-radius: 16px; padding: 20px 28px; margin-bottom: 32px;
                border: 1px solid rgba(108,92,231,0.15);">
        <p style="margin: 0; color: #8892A4; line-height: 1.6;">
        👋 <b style="color: #EAF0F6;">欢迎来到积分世界！</b> 这里是你攻克不定积分的秘密基地。<br>
        点击下方卡片浏览知识库各章节，或直接进入 💬 智能学习，让AI学长学姐为你量身定制学习路径！
        </p>
    </div>
    """, unsafe_allow_html=True)

    # 知识库章节卡片
    items = list(CHAPTERS.items())
    for row in range(0, len(items), 3):
        cols = st.columns(3)
        for col_idx in range(3):
            idx = row + col_idx
            if idx < len(items):
                key, ch = items[idx]
                with cols[col_idx]:
                    st.markdown(f"""
                    <div style="background: {ch['color']}10; border-radius: 16px; padding: 24px;
                                border: 1px solid {ch['color']}30; text-align: center;
                                transition: all 0.3s ease; cursor: pointer;
                                margin-bottom: 16px;"
                         onmouseover="this.style.borderColor='{ch['color']}80';this.style.transform='translateY(-4px)';this.style.boxShadow='0 8px 24px {ch['color']}20';"
                         onmouseout="this.style.borderColor='{ch['color']}30';this.style.transform='translateY(0)';this.style.boxShadow='none';"
                         onclick="window.parent.postMessage({{type: 'streamlit:setComponentValue', value: '{key}'}}, '*')">
                        <div style="font-size: 2.5em; margin-bottom: 8px;">{ch['icon']}</div>
                        <h3 style="color: {ch['color']}; margin: 4px 0; font-size: 1.1em;">{ch['name']}</h3>
                        <p style="color: #8892A4; font-size: 0.85em; margin: 0;">{ch['desc']}</p>
                    </div>
                    """, unsafe_allow_html=True)
                    if st.button("进入章节 →", key=f"home_btn_{key}", use_container_width=True):
                        st.session_state.page = "knowledge"
                        st.session_state.knowledge_topic = key
                        st.rerun()

    st.divider()
    c1, c2, c3 = st.columns([1, 2, 1])
    with c2:
        if st.button("💬 进入智能学习", type="primary", use_container_width=True):
            st.session_state.page = "chat"
            st.rerun()


# ==================== 知识库数据 ====================

BASIC_CONCEPTS = {
    "title": "基本概念",
    "sections": [
        {
            "title": "📘 原函数与不定积分",
            "cards": [
                {"type": "definition", "title": "定义", "content": "如果在区间 I 上，对任意 x∈I，有 F\'(x) = f(x)，则称 F(x) 为 f(x) 在区间 I 上的一个原函数。"},
                {"type": "theorem", "title": "定理", "content": "如果 F(x) 是 f(x) 的一个原函数，则 f(x) 的所有原函数可以表示为 F(x) + C，其中 C 为任意常数。"},
                {"type": "formula", "latex": r"\int f(x)\, dx = F(x) + C"},
                {"type": "keypoint", "content": "不定积分表示一族函数，不是某一个特定函数。C 代表了整个函数族在垂直方向上的平移。结果必须加 C，漏写 C 是概念性错误！"},
            ]
        },
        {
            "title": "📐 几何意义",
            "cards": [
                {"type": "text", "content": "不定积分 F(x) + C 表示一族曲线（积分曲线族），其中任意两条曲线在同一 x 处的切线互相平行（斜率都是 f(x)），它们之间只相差一个垂直方向的平移 C。"},
            ]
        },
        {
            "title": "📋 基本性质",
            "cards": [
                {"type": "property", "title": "线性性质", "content": r"∫ [f(x) + g(x)] dx = ∫ f(x) dx + ∫ g(x) dx    ∫ k·f(x) dx = k·∫ f(x) dx"},
                {"type": "property", "title": "微分与积分互逆", "content": r"d[∫ f(x) dx] = f(x) dx    ∫ F\'(x) dx = F(x) + C    [∫ f(x) dx]\' = f(x)"},
            ]
        },
    ]
}

BASIC_FORMULAS = {
    "title": "基本积分公式表",
    "groups": [
        {"name": "📊 幂函数类", "formulas": [
            (r"\int k\, dx", r"kx + C", "k 为常数"),
            (r"\int x^{\mu}\, dx", r"\frac{x^{\mu+1}}{\mu+1} + C", r"\mu \neq -1"),
            (r"\int \frac{1}{x}\, dx", r"\ln|x| + C", r"x \neq 0"),
        ]},
        {"name": "📈 指数函数类", "formulas": [
            (r"\int a^{x}\, dx", r"\frac{a^{x}}{\ln a} + C", r"a>0, a\neq1"),
            (r"\int e^{x}\, dx", r"e^{x} + C", ""),
        ]},
        {"name": "📐 三角函数类", "formulas": [
            (r"\int \sin x\, dx", r"-\cos x + C", ""),
            (r"\int \cos x\, dx", r"\sin x + C", ""),
            (r"\int \tan x\, dx", r"-\ln|\cos x| + C", ""),
            (r"\int \cot x\, dx", r"\ln|\sin x| + C", ""),
            (r"\int \sec x\, dx", r"\ln|\sec x + \tan x| + C", ""),
            (r"\int \csc x\, dx", r"\ln|\csc x - \cot x| + C", ""),
            (r"\int \sec^{2}x\, dx", r"\tan x + C", ""),
            (r"\int \csc^{2}x\, dx", r"-\cot x + C", ""),
            (r"\int \sec x \cdot \tan x\, dx", r"\sec x + C", ""),
            (r"\int \csc x \cdot \cot x\, dx", r"-\csc x + C", ""),
        ]},
        {"name": "🔺 反三角与双曲函数类", "formulas": [
            (r"\int \frac{1}{1+x^{2}}\, dx", r"\arctan x + C", ""),
            (r"\int \frac{1}{\sqrt{1-x^{2}}}\, dx", r"\arcsin x + C", ""),
            (r"\int \frac{1}{a^{2}+x^{2}}\, dx", r"\frac{1}{a}\arctan\frac{x}{a} + C", ""),
            (r"\int \frac{1}{\sqrt{a^{2}-x^{2}}}\, dx", r"\arcsin\frac{x}{a} + C", ""),
            (r"\int \frac{1}{x^{2}-a^{2}}\, dx", r"\frac{1}{2a}\ln\left|\frac{x-a}{x+a}\right| + C", ""),
            (r"\int \frac{1}{\sqrt{x^{2}+a^{2}}}\, dx", r"\ln\left|x + \sqrt{x^{2}+a^{2}}\right| + C", ""),
            (r"\int \frac{1}{\sqrt{x^{2}-a^{2}}}\, dx", r"\ln\left|x + \sqrt{x^{2}-a^{2}}\right| + C", ""),
        ]},
    ]
}

ERROR_LIBRARY = {
    "concepts": [
        {"code": "C-1", "error": "忘记加积分常数 C", "example": r"\int x\, dx = \frac{x^{2}}{2}（漏了 +C）", "fix": "不定积分表示的是一族函数，不是某一个特定函数。你的结果必须要加上积分常数 C。"},
        {"code": "C-2", "error": "混淆不定积分和定积分", "example": "不定积分得到具体数值", "fix": "不定积分的结果是一个函数（族），不是具体的数。你是在做不定积分，结果应该包含变量和常数 C。"},
        {"code": "C-3", "error": "认为所有初等函数的原函数都能用初等函数表示", "example": r"拼命想积出 \int e^{x^{2}}\, dx", "fix": "有些连续函数的原函数是无法用初等函数表示的，比如 e^(x²)、sin x/x 等。遇到这种积分，你不需要继续尝试了。"},
        {"code": "C-4", "error": "混淆凑微分和第二类换元", "example": "不清楚本质区别", "fix": "凑微分是复合函数求导的逆运算，不引入新变量；第二类换元是主动引入新变量来简化结构。它们的方向不同。"},
        {"code": "C-5", "error": "不理解微分号 d 的含义", "example": "把 dx 当成一个可以随意移动的因子", "fix": "dx 是微分，d(2x) = 2dx。凑微分就是利用这种关系来操作。"},
    ],
    "method": [
        {"code": "M-1", "error": "把凑微分题误选分部积分", "example": r"\int x \cdot e^{x^{2}}\, dx 选分部积分", "fix": "凑微分：xdx 恰好是 d(x²/2)，x 是 x² 的导数的一半。你看到乘积就想分部积分，但请注意 x 和 e^(x²) 中的 x² 是什么关系？"},
        {"code": "M-2", "error": "把分部积分题误选凑微分", "example": r"\int x \cdot \sin x\, dx 想凑微分", "fix": "凑微分需要被积函数中有复合函数的内层导数。这里有复合函数吗？x 的导数是 1，和 sin x 没有复合关系。这是'幂×三角'型，用分部积分法。"},
        {"code": "M-3", "error": "把三角代换题误选根式代换", "example": r"\int \sqrt{a^{2}-x^{2}}\, dx 用根式代换", "fix": "看到 √(a²-x²) 这种标准形式，应该用三角代换 x = a·sin t，这样可以利用 sin²t + cos²t = 1 消去根号。"},
        {"code": "M-4", "error": "把简单根式代换的题用三角代换", "example": r"\int \sqrt{x-1}\, dx 用三角代换", "fix": "三角代换主要针对 √(a²±x²) 或 √(x²-a²) 的标准形式。这个根号里面只有 x-1，直接令整个根式 = t 会简单很多。"},
        {"code": "M-5", "error": "看到分式就部分分式，忽略凑微分", "example": r"\int \frac{2x+3}{x^{2}+3x+5}\, dx", "fix": "先检查一下：分子是不是分母导数的常数倍？这里是，可以直接用 ∫ P'(x)/P(x) dx = ln|P(x)| + C。"},
    ],
    "calculation": [
        {"code": "D-1", "error": "忘记补偿系数", "example": r"\int \cos 2x\, dx = \sin 2x + C", "fix": "凑完微分后要检查系数。d(2x) = 2dx，所以 dx = (1/2)d(2x)，这个 1/2 必须乘在外面。用求导验证：对 sin 2x 求导得到 2cos 2x，而不是 cos 2x。"},
        {"code": "D-2", "error": "系数补偿算反", "example": r"\int x \cdot e^{x^{2}}\, dx = 2e^{x^{2}} + C", "fix": "xdx 等于多少？xdx = (1/2)d(x²)，不是 2d(x²)。积分号外面的系数应该是 1/2，不是 2。求导回去验证一下。"},
        {"code": "D-3", "error": "用错基本积分公式", "example": r"\int \frac{1}{1+u^{2}}\, du = \ln(1+u^{2}) + C", "fix": "你的基本积分公式记混了。∫ 1/(1+u²) du 对应的结果是 arctan u，不是 ln。∫ 1/u du 才是 ln|u|。"},
        {"code": "T-1", "error": "换元后忘记替换 dx", "example": "令 x = a·sin t 后仍写 dx", "fix": "你做了变量代换 x = a·sin t，被积表达式里的 dx 也要同步替换。对等式两边求导：dx = a·cos t dt。"},
        {"code": "T-2", "error": "忘记代回原变量", "example": "结果用 t 表达，如 sin t + C", "fix": "题目要求用 x 表达结果。你设了 x = a·sin t，需要把 t 用 x 表示，或者画辅助三角形把 sin t、cos t 等用 x 写出来。"},
        {"code": "T-3", "error": "辅助三角形画错", "example": "x = a·sin t 时画错边的关系", "fix": "画辅助三角形：x = a·sin t，即 sin t = x/a。正弦是对边/斜边，所以对边是 x，斜边是 a。邻边用勾股定理：√(a²-x²)。"},
        {"code": "P-1", "error": "u 和 dv 选反", "example": r"\int x \cdot \ln x\, dx 选 u=x", "fix": "回顾一下 LIATE/反对幂指三的顺序。ln x 排在 x 前面，应该选 ln x 作 u。这样 ln x 求导后变成 1/x，整个积分才会变简单。"},
        {"code": "P-2", "error": "公式符号写错", "example": r"\int u\, dv = uv + \int v\, du", "fix": "分部积分公式是 ∫ u dv = uv - ∫ v du。这是从 (uv)' = u'v + uv' 移项推导的，移项后是减号，不是加号。"},
        {"code": "P-3", "error": "循环积分解方程错误", "example": r"\int e^{x}\cos x\, dx 忘了继续解", "fix": "很好，你发现了循环积分！现在解方程：I = (表达式) - I，移项得 2I = (表达式)，所以 I = (表达式)/2。别忘了加 C。"},
        {"code": "A-1", "error": "三角恒等式用错", "example": r"\sin^{2}x = 1 - \cos^{2}x（对但没用对场景）", "fix": "sin²x 可以写成 1-cos²x，也可以写成 (1-cos2x)/2。对于积分 ∫ sin²x dx，用倍角公式降次更方便。"},
    ]
}

EXERCISES = {
    "identify": [
        {"no": 1, "problem": r"\int x \cdot \sin(x^{2})\, dx", "answer": "凑微分", "reason": r"xdx = \frac{1}{2}d(x^{2})"},
        {"no": 2, "problem": r"\int x \cdot \sin x\, dx", "answer": "分部积分", "reason": "幂×三角，无导数关系"},
        {"no": 3, "problem": r"\int \sqrt{1-4x^{2}}\, dx", "answer": "第二类换元", "reason": r"\sqrt{a^{2}-x^{2}} 型"},
        {"no": 4, "problem": r"\int \ln x\, dx", "answer": "分部积分", "reason": "单函数型"},
        {"no": 5, "problem": r"\int e^{x} \cdot \cos x\, dx", "answer": "分部积分", "reason": "循环型"},
        {"no": 6, "problem": r"\int \frac{\arcsin x}{\sqrt{1-x^{2}}}\, dx", "answer": "凑微分", "reason": r"\frac{1}{\sqrt{1-x^{2}}}dx = d(\arcsin x)"},
        {"no": 7, "problem": r"\int \frac{1}{\sqrt{x^{2}+2x+5}}\, dx", "answer": "第二类换元", "reason": "先配方为 √((x+1)²+4)"},
        {"no": 8, "problem": r"\int x \cdot e^{-x^{2}}\, dx", "answer": "凑微分", "reason": r"xdx = \frac{1}{2}d(x^{2})"},
        {"no": 9, "problem": r"\int x \cdot \arctan x\, dx", "answer": "分部积分", "reason": "幂×反三角"},
        {"no": 10, "problem": r"\int \sin^{3}x \cdot \cos x\, dx", "answer": "凑微分", "reason": r"\cos x\, dx = d(\sin x)"},
        {"no": 11, "problem": r"\int x \cdot \sqrt{x-1}\, dx", "answer": "第二类换元", "reason": "根式代换 t = √(x-1)"},
        {"no": 12, "problem": r"\int (\ln x)^{2}\, dx", "answer": "分部积分", "reason": "两次分部积分"},
        {"no": 13, "problem": r"\int \frac{1}{x^{2}\sqrt{x^{2}-1}}\, dx", "answer": "第二类换元", "reason": "倒代换 x = 1/t"},
        {"no": 14, "problem": r"\int \sec^{3}x\, dx", "answer": "分部积分", "reason": "递推型"},
        {"no": 15, "problem": r"\int \frac{2x+3}{x^{2}+3x+5}\, dx", "answer": "凑微分", "reason": "分子恰为分母导数"},
    ],
    "calculate": [
        {"no": 1, "problem": r"\int x^{2} \cdot \ln x\, dx", "method": "分部积分，u = ln x", "answer": r"\frac{1}{3}x^{3}\ln x - \frac{x^{3}}{9} + C"},
        {"no": 2, "problem": r"\int e^{x} \cdot \sin x\, dx", "method": "分部积分（循环型）", "answer": r"\frac{1}{2}e^{x}(\sin x - \cos x) + C"},
        {"no": 3, "problem": r"\int x \cdot e^{x^{2}}\, dx", "method": r"凑微分，xdx = \frac{1}{2}d(x^{2})", "answer": r"\frac{1}{2}e^{x^{2}} + C"},
        {"no": 4, "problem": r"\int \frac{1}{1+\sqrt{x}}\, dx", "method": "根式代换，t = √x", "answer": r"2\sqrt{x} - 2\ln(1+\sqrt{x}) + C"},
        {"no": 5, "problem": r"\int \sqrt{4-x^{2}}\, dx", "method": "三角代换，x = 2sin t", "answer": r"2\arcsin\frac{x}{2} + \frac{x}{2}\sqrt{4-x^{2}} + C"},
        {"no": 6, "problem": r"\int x \cdot \arctan x\, dx", "method": "分部积分，u = arctan x", "answer": r"\frac{1}{2}(x^{2}+1)\arctan x - \frac{x}{2} + C"},
        {"no": 7, "problem": r"\int \frac{\sin(\ln x)}{x}\, dx", "method": r"凑微分，\frac{1}{x}dx = d(\ln x)", "answer": r"-\cos(\ln x) + C"},
        {"no": 8, "problem": r"\int \frac{1}{\sqrt{x^{2}+a^{2}}}\, dx", "method": "三角代换，x = a·tan t", "answer": r"\ln\left|x + \sqrt{x^{2}+a^{2}}\right| + C"},
        {"no": 9, "problem": r"\int \frac{\ln x}{x^{2}}\, dx", "method": "分部积分，u = ln x", "answer": r"-\frac{\ln x + 1}{x} + C"},
        {"no": 10, "problem": r"\int \sec^{3}x\, dx", "method": "分部积分（递推型）", "answer": r"\frac{1}{2}(\sec x \cdot \tan x + \ln|\sec x + \tan x|) + C"},
    ],
    "challenge": [
        {"no": 1, "problem": r"\int e^{\sqrt{x}}\, dx", "hint": "先根式代换 t = √x，再分部积分", "answer": r"2e^{\sqrt{x}}(\sqrt{x} - 1) + C"},
        {"no": 2, "problem": r"\int \sin(\sqrt{x})\, dx", "hint": "先根式代换 t = √x，再分部积分", "answer": r"-2\sqrt{x}\cos\sqrt{x} + 2\sin\sqrt{x} + C"},
        {"no": 3, "problem": r"\int x \cdot \sin x \cdot \cos x\, dx", "hint": "先用倍角公式 sin 2x = 2sin x·cos x", "answer": r"-\frac{x}{4}\cos 2x + \frac{1}{8}\sin 2x + C"},
        {"no": 4, "problem": r"\int \sqrt{1+\sin x}\, dx", "hint": r"三角恒等变形：1+\sin x = (\sin\frac{x}{2}+\cos\frac{x}{2})^{2}", "answer": r"-2\sqrt{1-\sin x} + C"},
        {"no": 5, "problem": r"\int \frac{1}{x^{3}\sqrt{x^{2}-1}}\, dx", "hint": "倒代换 x = 1/t", "answer": r"\frac{1}{2}\left[\arcsin\frac{1}{x} + \frac{\sqrt{x^{2}-1}}{x^{2}}\right] + C"},
    ]
}


# ==================== 章节渲染函数 ====================
def render_chapter_header(topic_id: str):
    ch = CHAPTERS.get(topic_id, {"name": topic_id, "icon": "📚", "color": "#6C5CE7", "desc": ""})
    st.markdown(f"""
    <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 4px;">
        <span style="font-size: 2.5em;">{ch['icon']}</span>
        <div>
            <h1 style="margin: 0; color: {ch['color']};">{ch['name']}</h1>
            <p style="margin: 0; color: #888;">{ch['desc']}</p>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_concepts():
    render_chapter_header("concepts")
    for section in BASIC_CONCEPTS["sections"]:
        with st.expander(section["title"]):
            for card in section["cards"]:
                if card["type"] == "definition":
                    with st.container(border=True):
                        st.markdown(f"**📝 {card['title']}**：{card['content']}")
                elif card["type"] == "theorem":
                    with st.container(border=True):
                        st.markdown(f"**📐 {card['title']}**：{card['content']}")
                elif card["type"] == "formula":
                    st.latex(card["latex"])
                elif card["type"] == "keypoint":
                    st.warning(card["content"])
                elif card["type"] == "text":
                    st.info(card["content"])
                elif card["type"] == "property":
                    with st.container(border=True):
                        st.markdown(f"**🔢 {card['title']}**：{card['content']}")


def render_formulas():
    render_chapter_header("formulas")
    st.caption("📌 以下公式必须熟记，是积分计算的基石！")
    for group in BASIC_FORMULAS["groups"]:
        with st.expander(group["name"]):
            for left, right, cond in group["formulas"]:
                cols = st.columns([3, 3, 2])
                with cols[0]:
                    st.latex(left)
                with cols[1]:
                    st.latex("= " + right)
                with cols[2]:
                    if cond:
                        st.caption(f"条件：{cond}")
                st.markdown("---")


def render_error_library():
    render_chapter_header("errors")
    tab1, tab2, tab3 = st.tabs(["❌ 概念性错误", "🎯 方法选择错误", "✏️ 计算错误"])
    with tab1:
        for err in ERROR_LIBRARY["concepts"]:
            with st.expander(f"**{err['code']}** {err['error']}"):
                st.error("❌ 错误示例：")
                render_formula_or_text(err['example'])
                st.success("✅ 正确理解：")
                render_formula_or_text(err['fix'])
    with tab2:
        for err in ERROR_LIBRARY["method"]:
            with st.expander(f"**{err['code']}** {err['error']}"):
                st.error("❌ 错误示例：")
                render_formula_or_text(err['example'])
                st.success("✅ 正确判断：")
                render_formula_or_text(err['fix'])
    with tab3:
        for err in ERROR_LIBRARY["calculation"]:
            with st.expander(f"**{err['code']}** {err['error']}"):
                st.error("❌ 错误示例：")
                render_formula_or_text(err['example'])
                st.success("✅ 正确做法：")
                render_formula_or_text(err['fix'])


# ==================== 收藏辅助函数 ====================
def _is_favorite(problem: str) -> bool:
    return any(f.get("problem") == problem for f in st.session_state.favorites)

def _toggle_favorite(ex: dict, category: str):
    problem = ex.get("problem", "")
    existing = [i for i, f in enumerate(st.session_state.favorites) if f.get("problem") == problem]
    if existing:
        st.session_state.favorites.pop(existing[0])
    else:
        st.session_state.favorites.append({
            "problem": problem,
            "answer": ex.get("answer", ""),
            "method": ex.get("method", ex.get("answer", "")),
            "category": category,
            "no": ex.get("no", "?")
        })


def render_exercises():
    render_chapter_header("exercises")
    tab1, tab2, tab3 = st.tabs(["🔍 辨识训练", "✏️ 计算训练", "🏆 混合挑战"])
    with tab1:
        st.caption("判断下列积分最适合用哪种方法：")
        for ex in EXERCISES["identify"]:
            with st.expander(f"第 {ex['no']} 题"):
                st.latex(ex["problem"])
                st.success(f"✅ 答案：**{ex['answer']}**")
                st.markdown(f"— ${ex['reason']}$")
                is_fav = _is_favorite(ex["problem"])
                icon = "⭐" if is_fav else "☆"
                if st.button(f"{icon} 收藏", key=f"fav_identify_{ex['no']}", use_container_width=True):
                    _toggle_favorite(ex, "identify")
                    st.rerun()
    with tab2:
        st.caption("完整计算下列积分：")
        for ex in EXERCISES["calculate"]:
            with st.expander(f"第 {ex['no']} 题"):
                st.latex(ex["problem"])
                st.info("💡 方法提示：")
                st.markdown(f"${ex['method']}$")
                st.success("✅ 答案：")
                st.latex(ex["answer"])
                is_fav = _is_favorite(ex["problem"])
                icon = "⭐" if is_fav else "☆"
                if st.button(f"{icon} 收藏", key=f"fav_calculate_{ex['no']}", use_container_width=True):
                    _toggle_favorite(ex, "calculate")
                    st.rerun()
    with tab3:
        st.caption("不提示方法，独立完成：")
        for ex in EXERCISES["challenge"]:
            with st.expander(f"第 {ex['no']} 题"):
                st.latex(ex["problem"])
                st.info("💡 提示：")
                st.markdown(f"${ex['hint']}$")
                st.success("✅ 答案：")
                st.latex(ex["answer"])
                is_fav = _is_favorite(ex["problem"])
                icon = "⭐" if is_fav else "☆"
                if st.button(f"{icon} 收藏", key=f"fav_challenge_{ex['no']}", use_container_width=True):
                    _toggle_favorite(ex, "challenge")
                    st.rerun()


def render_rational():
    render_chapter_header("rational")
    with st.expander("📖 一般思路"):
        st.markdown("""
        对于 ∫ P(x)/Q(x) dx（P(x) 和 Q(x) 均为多项式）：

        **第一步**：先看能否凑微分。检查 P(x) 是否恰好是 Q(x)（或 Q(x) 的一部分）的导数的常数倍。

        **第二步**：判断是否为假分式。如果分子的次数 ≥ 分母的次数，先用多项式除法化为**多项式 + 真分式**。

        **第三步**：对真分式进行**部分分式分解**。
        """)

    with st.expander("📋 部分分式分解"):
        st.markdown("""
        将分母分解为一次因式和不可约二次因式的乘积，然后将真分式拆分为以下四种基本部分分式之和：
        """)

        data = [
            ("分母因子类型", "对应的部分分式形式"),
            (r"(x-a)", r"\frac{A}{x-a}"),
            (r"(x-a)^{n}", r"\frac{A_{1}}{x-a} + \frac{A_{2}}{(x-a)^{2}} + \dots + \frac{A_{n}}{(x-a)^{n}}"),
            (r"x^{2}+px+q\ (\Delta<0)", r"\frac{Ax+B}{x^{2}+px+q}"),
            (r"(x^{2}+px+q)^{n}", r"\frac{A_{1}x+B_{1}}{x^{2}+px+q} + \dots + \frac{A_{n}x+B_{n}}{(x^{2}+px+q)^{n}}"),
        ]
        for i, (left, right) in enumerate(data):
            if i == 0:
                st.markdown(f"**{left}**：{right}")
            else:
                with st.container(border=True):
                    c1, c2 = st.columns([1, 2])
                    with c1:
                        st.latex(left)
                    with c2:
                        st.latex("\rightarrow " + right)

        st.info("**待定系数法**：将所有部分分式通分，令分子与原分子恒等，解出系数。")


def render_trig():
    render_chapter_header("trig")
    with st.expander("📖 万能代换（半角代换）"):
        st.markdown("""
        令 t = tan(x/2)，则：
        """)
        st.latex(r"\sin x = \frac{2t}{1+t^{2}},\quad \cos x = \frac{1-t^{2}}{1+t^{2}},\quad dx = \frac{2}{1+t^{2}}\, dt")
        st.caption("此代换可将任何三角函数有理式化为有理函数积分。通用但计算量较大。")

    with st.expander("📋 简化代换"):
        data = [
            ("被积函数关于 sin x 是奇函数", "令 t = cos x"),
            ("被积函数关于 cos x 是奇函数", "令 t = sin x"),
            ("被积函数是 sin x 和 cos x 的偶函数", "令 t = tan x"),
        ]
        for cond, sub in data:
            with st.container(border=True):
                st.markdown(f"**条件**：{cond}")
                st.success(f"**代换**：{sub}")


# ==================== 页面渲染：知识点详情 ====================
def render_knowledge(topic_id: str):
    # key 映射：CHAPTERS -> KNOWLEDGE_BASE
    key_map = {"substitution-1": "u_sub", "substitution-2": "trig_sub", "parts": "parts"}
    mapped_id = key_map.get(topic_id, topic_id)

    # 新章节路由
    if topic_id == "concepts":
        render_concepts()
    elif topic_id == "formulas":
        render_formulas()
    elif topic_id == "errors":
        render_error_library()
    elif topic_id == "exercises":
        render_exercises()
    elif topic_id == "rational":
        render_rational()
    elif topic_id == "trig":
        render_trig()
    elif mapped_id in KNOWLEDGE_BASE:
        # 原有的三个方法章节
        topic = KNOWLEDGE_BASE[mapped_id]

        st.markdown(f"""
        <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 4px;">
            <span style="font-size: 2.5em;">{topic['icon']}</span>
            <div>
                <h1 style="margin: 0; color: {topic['color']};">{topic['name']}</h1>
                <p style="margin: 0; color: #888;">{topic['alt_name']}</p>
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.info(topic["core_idea"])

        with st.expander("📐 核心公式"):
            st.latex(topic["formula"])

        with st.expander("🔑 关键识别信号"):
            st.success(topic["key_signal"])

        with st.expander("📋 适用场景"):
            for item in topic["when_to_use"]:
                st.markdown(f"- ${item}$")

        if "u_priority" in topic:
            with st.expander("📊 u 的选择优先级"):
                st.caption("口诀：反对幂指三（排前面的优先选作 u）")
                for item in topic["u_priority"]:
                    st.markdown(f"${item}$")

        with st.expander("📝 典型例题"):
            for ex in topic["examples"]:
                with st.container():
                    st.latex(ex["problem"])
                    cols = st.columns([1, 1])
                    with cols[0]:
                        st.caption(f"💡 提示：{ex['hint']}")
                    with cols[1]:
                        st.caption(f"🎯 方法：{ex['method']}")
                    st.markdown("---")

        with st.expander("⚠️ 常见错误警示"):
            for err in topic["common_errors"]:
                with st.container():
                    st.error(f"❌ {err['error']}")
                    st.success("✅ 修正：")
                    render_formula_or_text(err['fix'])
                    st.markdown("---")
    else:
        st.error("知识点不存在")
        return

    # 导航
    st.divider()
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("🏠 返回主页", use_container_width=True):
            st.session_state.page = "home"
            st.rerun()
    with c2:
        all_topics = list(CHAPTERS.keys())
        idx = all_topics.index(topic_id) if topic_id in all_topics else 0
        next_topic = all_topics[(idx + 1) % len(all_topics)]
        next_name = CHAPTERS[next_topic]["name"]
        if st.button(f"下一章：{next_name} →", use_container_width=True):
            st.session_state.knowledge_topic = next_topic
            st.rerun()
    with c3:
        if st.button("💬 进入智能学习", type="primary", use_container_width=True):
            st.session_state.page = "chat"
            st.rerun()


# ==================== 页面渲染：学习助手 ====================
def render_chat():
    stage = st.session_state.stage

    # 侧边栏：学习状态
    with st.sidebar:
        st.header("📊 学习状态")
        stages = ["diagnosis", "method", "step", "variation", "challenge", "review"]
        stage_names = {
            "diagnosis": "🔍 诊断", "method": "🎯 辨识",
            "step": "📝 步骤", "variation": "🔄 变式",
            "challenge": "🏆 挑战", "review": "📈 总结"
        }
        stage_status = {
            "diagnosis": "已完成" if st.session_state.diagnosis_report else "进行中",
            "method": f"{min(st.session_state.method_training_count, 5)}/5",
            "step": f"{st.session_state.step_total_count}/3" if not st.session_state.step_training_completed else "已完成",
            "variation": f"{st.session_state.variation_total_count}/2" if not st.session_state.variation_completed else "已完成",
            "challenge": f"{st.session_state.challenge_total_count}/1" if not st.session_state.challenge_completed else "已完成",
            "review": "已生成" if st.session_state.stage == "review" else "未开始"
        }

        for s in stages:
            label = f"{stage_names[s]} — {stage_status[s]}"
            if s == stage:
                st.markdown(f"👉 **{label}**")
            else:
                if st.button(label, key=f"stage_btn_{s}", use_container_width=True):
                    load_stage(s)
                    st.rerun()

        # 成长进度条
        progress = 0
        if st.session_state.diagnosis_report:
            progress += 15
        progress += min(st.session_state.method_training_count * 3, 15)
        if st.session_state.step_training_completed:
            progress += 20
        if st.session_state.variation_completed:
            progress += 20
        if st.session_state.challenge_completed:
            progress += 20
        if st.session_state.stage == "review":
            progress += 10
        progress = min(progress, 100)

        st.divider()
        st.subheader(f"⭐ 积分熟练度：{progress}%")
        st.progress(progress / 100)
        if progress == 100:
            st.balloons()
            st.success("🎉 恭喜！你已成为积分大师！")

        st.divider()
        profile = st.session_state.user_profile
        if profile["primary_bottleneck"]:
            st.caption(f"🎯 当前瓶颈：{profile['primary_bottleneck']}")
        if st.session_state.error_history:
            st.caption(f"📝 错误记录：{len(st.session_state.error_history)} 次")

        # 错题本
        active_wrong = [wa for wa in st.session_state.wrong_answers if not wa.get('eliminated', False)]
        wrong_count = len(active_wrong)
        st.divider()
        if wrong_count > 0:
            st.subheader(f"📕 错题本 ({wrong_count})")
            with st.expander("查看最近错题"):
                for i, wa in enumerate(reversed(active_wrong[-5:])):
                    actual_idx = len(active_wrong) - 1 - i
                    cols = st.columns([3, 2, 2])
                    with cols[0]:
                        st.caption(f"**{wa.get('error_subtype', wa['error_type'])}** | {wa['stage']}")
                        if wa['stage'] == 'diagnosis':
                            st.latex(wa['question'])
                        else:
                            q_text = wa['question']
                            st.write(q_text[:50] + "..." if len(q_text) > 50 else q_text)
                    with cols[1]:
                        review_c = wa.get('review_count', 0)
                        st.caption(f"🔄 回顾 {review_c} 次")
                        st.caption(f"❌ {wa['user_answer'][:20]}...")
                    with cols[2]:
                        can_eliminate = review_c >= 3
                        if st.button("🗑️ 剔除", key=f"elim_{actual_idx}", disabled=not can_eliminate, help="回顾3次以上可剔除"):
                            st.session_state.wrong_answers[actual_idx]['eliminated'] = True
                            st.rerun()
            if st.button("🔄 重做所有错题", key="btn_review_wrong", use_container_width=True):
                save_current_stage()
                st.session_state.stage = "method"
                st.session_state.sub_stage = "in_progress"
                st.session_state.messages = []
                st.session_state.wrong_review_mode = True
                wrong_list = active_wrong[:3]
                prompt = "请根据以下学生的错题记录，出3道类似的测验题。先出第一道题，等学生回答。学生答对或给出合理思路后再出下一道。3道题完成后，给出薄弱点分析和改进建议。\n\n错题记录：\n"
                for wa in wrong_list:
                    q_text = wa['question'] if wa['stage'] == 'diagnosis' else wa['question'][:100]
                    prompt += f"- 题目：{q_text}，学生错误：{wa['user_answer'][:50]}，错误类型：{wa.get('error_subtype', wa['error_type'])}\n"
                add_message("user", prompt)
                reply = call_deepseek_api(st.session_state.messages)
                add_message("assistant", "[错题测验] " + reply)
                st.rerun()
        else:
            st.caption("📕 错题本：暂无错题 👍")

        st.divider()
        if st.button("🗑️ 重置学习进度", type="secondary"):
            for key in list(st.session_state.keys()):
                if key not in ["page", "knowledge_topic", "initialized"]:
                    del st.session_state[key]
            st.session_state.stage = "diagnosis"
            st.session_state.sub_stage = "intro"
            st.session_state.messages = []
            st.session_state.diagnosis_index = 0
            st.session_state.diagnosis_answers = []
            st.session_state.diagnosis_report = None
            st.session_state.method_training_count = 0
            st.session_state.method_training_correct = 0
            st.session_state.step_training_completed = False
            st.session_state.step_correct_count = 0
            st.session_state.step_total_count = 0
            st.session_state.variation_completed = False
            st.session_state.variation_correct_count = 0
            st.session_state.variation_total_count = 0
            st.session_state.challenge_completed = False
            st.session_state.challenge_correct_count = 0
            st.session_state.challenge_total_count = 0
            st.session_state.error_history = []
            st.session_state.wrong_answers = []
            st.session_state.wrong_review_mode = False
            st.session_state.user_profile = {
                "primary_bottleneck": None,
                "secondary_bottleneck": None,
                "learning_style": None,
                "method_mastery": defaultdict(int),
                "common_errors": Counter()
            }
            # 清除阶段备份
            for s in ["diagnosis", "method", "step", "variation", "challenge", "review"]:
                st.session_state[f"__{s}_messages"] = []
                st.session_state[f"__{s}_sub_stage"] = "intro"
            st.rerun()

    # 主内容区
    if stage == "diagnosis":
        render_diagnosis_chat()
    elif stage == "review":
        render_learning_report()
    else:
        render_training_chat()

    # 统一输入区
    if st.session_state.sub_stage == "in_progress":
        prompts = {
            "diagnosis": "说出你的方法选择和理由...",
            "method": "说出方法和理由...",
            "step": "输入你的计算步骤...",
            "variation": "独立完成这道题...",
            "challenge": "解答这道综合题..."
        }
        user_input = st.chat_input(prompts.get(stage, "请输入..."))
        if user_input:
            handle_user_input(user_input)
            st.rerun()


def render_diagnosis_chat():
    st.title("🔍 学习诊断")
    idx = st.session_state.diagnosis_index

    if idx == 0 and st.session_state.sub_stage == "intro":
        st.info("""
        **欢迎来到不定积分学习助手！**

        在开始正式学习之前，我们需要先了解你的学习现状。
        请完成 **5 道诊断题**，只需说出你认为该用什么方法及理由，不需要完整计算。

        这有助于我识别你的真实学习瓶颈，后续为你定制学习策略。
        """)
        if st.button("开始诊断", type="primary"):
            st.session_state.sub_stage = "in_progress"
            st.rerun()
        return

    # 显示对话历史（只显示已完成题目的反馈）
    for msg in st.session_state.messages:
        if msg["role"] == "assistant":
            with st.chat_message("assistant"):
                st.markdown(preprocess_latex(msg["content"]))
        else:
            with st.chat_message("user"):
                st.markdown(preprocess_latex(msg["content"]))

    # 当前题目用独立小黑框展示
    if st.session_state.sub_stage == "in_progress" and idx < len(DIAGNOSIS_BANK):
        q = DIAGNOSIS_BANK[idx]
        with st.container(border=True):
            st.markdown(f"**🔍 诊断题 {idx + 1} / {len(DIAGNOSIS_BANK)}**")
            st.latex(q["problem"])
            st.caption("请说出你的方法选择和理由，不需要完整计算。")

    if st.session_state.sub_stage == "completed" and st.session_state.diagnosis_report:
        st.success("诊断完成！")
        st.markdown(st.session_state.diagnosis_report)
        if st.button("进入正式学习", type="primary"):
            st.session_state.stage = "method"
            st.session_state.sub_stage = "intro"
            st.session_state.messages = []
            st.rerun()


def render_training_chat():
    stage = st.session_state.stage
    titles = {
        "method": "🎯 方法辨识训练",
        "step": "📝 步骤引导训练",
        "variation": "🔄 变式迁移训练",
        "challenge": "🏆 综合挑战"
    }
    st.title(titles.get(stage, "学习训练"))

    if st.session_state.sub_stage == "intro":
        intros = {
            "method": "本阶段重点训练你**快速判断积分方法**的能力。我会出一道题，你说出方法和理由，不需要完整计算。",
            "step": "本阶段重点训练**分步计算**。我会引导你一步步完成，每步我都会判断对错并给出针对性反馈。",
            "variation": "本阶段测试你的**迁移能力**。题目会和之前相似但有变化，不提示方法，请独立完成。",
            "challenge": "本阶段是**综合挑战**。一道综合题，无任何提示，请独立完成。"
        }
        st.info(intros.get(stage, ""))
        if st.button("开始", type="primary"):
            st.session_state.sub_stage = "in_progress"
            prompts = {
                "method": "请开始方法辨识训练，出第一道辨识题。要求学生说出方法和理由，不需要计算。",
                "step": "请开始步骤引导训练，出一道计算题。先确认方法，然后引导学生分步计算。",
                "variation": "请开始变式迁移训练，出一道和之前相似但有变化的题。不给方法提示。",
                "challenge": "请开始综合挑战，出一道综合题。不给任何提示。"
            }
            add_message("user", prompts.get(stage, "请开始训练。"))
            reply = call_deepseek_api(st.session_state.messages)
            add_message("assistant", reply)
            st.rerun()
        return

    # 显示对话历史：反馈和回答正常显示，含题目的 assistant 消息用 bordered container 展示
    st.subheader("💬 对话")
    for msg in st.session_state.messages:
        if msg["role"] == "user":
            with st.chat_message("user"):
                st.markdown(preprocess_latex(msg["content"]))
        else:
            content = msg["content"]
            # 如果 assistant 消息包含积分式子 \int，说明是题目，用 bordered container
            if "\\int" in content:
                with st.container(border=True):
                    st.markdown("**📝 当前题目**")
                    st.markdown(preprocess_latex(content))
            else:
                with st.chat_message("assistant"):
                    st.markdown(preprocess_latex(content))

    # 快捷操作
    st.divider()
    if stage == "method":
        if st.button("🎯 换一道辨识题", key="btn_change"):
            add_message("user", "请换一道辨识题。")
            reply = call_deepseek_api(st.session_state.messages)
            add_message("assistant", reply)
            st.rerun()
    elif stage == "step":
        if st.button("📝 换一道计算题", key="btn_change"):
            add_message("user", "请换一道计算题。")
            reply = call_deepseek_api(st.session_state.messages)
            add_message("assistant", reply)
            st.rerun()
    elif stage in ["variation", "challenge"]:
        st.caption("💪 坚持住，独立完成这道题！")

    # 各阶段完成条件
    complete_conditions = {
        "method": (st.session_state.method_training_correct >= 5, f"需答对5题（当前{st.session_state.method_training_correct}题）"),
        "step": (st.session_state.step_correct_count >= 3, f"需答对3步（当前{st.session_state.step_correct_count}步）"),
        "variation": (st.session_state.variation_correct_count >= 2, f"需答对2题（当前{st.session_state.variation_correct_count}题）"),
        "challenge": (st.session_state.challenge_correct_count >= 1, f"需答对1题（当前{st.session_state.challenge_correct_count}题）"),
    }
    can_complete, complete_hint = complete_conditions.get(stage, (True, ""))

    cols = st.columns(3)
    with cols[1]:
        btn_label = f"✅ 标记完成 ({complete_hint})"
        if st.button(btn_label, type="primary", key="btn_complete", disabled=not can_complete):
            if stage == "method":
                st.session_state.method_training_count = 999
            elif stage == "step":
                st.session_state.step_training_completed = True
            elif stage == "variation":
                st.session_state.variation_completed = True
            elif stage == "challenge":
                st.session_state.challenge_completed = True
            advance_stage()
            st.rerun()

    with cols[2]:
        with st.popover("📊 薄弱点分析"):
            if st.session_state.error_history:
                st.subheader("近期错误分布")
                recent = st.session_state.error_history[-10:]
                error_types = Counter([e["type"] for e in recent])
                for err_type, count in error_types.most_common():
                    st.write(f"- **{err_type}**：{count} 次")
                st.divider()
                st.subheader("详细记录")
                for e in recent:
                    with st.container(border=True):
                        st.caption(f"**{e['type']}** ({e['subtype']}) | {e['context']}")
                        st.write(e['content'])
            else:
                st.write("暂无错误记录 👍")
                st.caption("继续保持！")


# ==================== 学习报告 ====================
def render_learning_report():
    st.header("📈 学习总结报告")
    profile = st.session_state.user_profile
    errors = st.session_state.error_history

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("学习档案")
        st.write(f"**主要瓶颈**：{profile['primary_bottleneck'] or '未诊断'}")
        st.write(f"**次要瓶颈**：{profile['secondary_bottleneck'] or '无'}")
        st.write(f"**方法辨识完成**：{st.session_state.method_training_count} 题")
        st.write(f"**步骤训练完成**：{'是' if st.session_state.step_training_completed else '否'}")
        st.write(f"**变式训练完成**：{'是' if st.session_state.variation_completed else '否'}")
        st.write(f"**综合挑战完成**：{'是' if st.session_state.challenge_completed else '否'}")

    with col2:
        st.subheader("错误分布")
        if errors:
            error_counts = Counter([e["type"] for e in errors])
            for err_type, count in error_counts.most_common():
                st.write(f"- {err_type}: {count} 次")
        else:
            st.write("暂无错误记录")

    st.divider()
    st.subheader("🤔 为什么这样学更高效？")
    st.markdown("""
    **传统刷题的问题**：
    - 做错题了只能看标准答案，不知道"自己到底错在哪"
    - 变式题得自己去找，效率低还容易找不到合适的
    - 老师没法一对一盯着每个人的薄弱点练

    **AI辅导的优势**：
    - 🔍 **精准把脉**：不只是说"你错了"，而是揪出"你总是凑不对微分"这个具体毛病
    - 🎯 **对症下药**：概念不清就狂练辨识，推理断层就拆细步骤，哪里不会练哪里
    - 🔄 **自动变式**：AI会主动出"长得像但不一样"的题，测试你是不是真会了
    - ⏰ **随时陪伴**：半夜刷题也有AI陪练，不用等答疑时间

    **核心差异**：这不是"AI讲题工具"，而是专属于你的**积分修炼手册**，每一步都为你量身定制！
    """)

    if st.button("重新开始学习", type="primary"):
        for key in list(st.session_state.keys()):
            if key not in ["page", "knowledge_topic", "initialized"]:
                del st.session_state[key]
        st.session_state.stage = "diagnosis"
        st.session_state.sub_stage = "intro"
        st.session_state.messages = []
        st.session_state.error_history = []
        st.session_state.user_profile = {
            "primary_bottleneck": None,
            "secondary_bottleneck": None,
            "learning_style": None,
            "method_mastery": defaultdict(int),
            "common_errors": Counter()
        }
        for s in ["diagnosis", "method", "step", "variation", "challenge", "review"]:
            st.session_state[f"__{s}_messages"] = []
            st.session_state[f"__{s}_sub_stage"] = "intro"
        st.rerun()


# ==================== 知识图谱数据 ====================
KNOWLEDGE_GRAPH_DATA = [
    {
        "name": "不定积分知识",
        "symbolSize": 28,
        "itemStyle": {"color": "#6C5CE7", "borderColor": "#A29BFE", "borderWidth": 3, "shadowBlur": 20, "shadowColor": "rgba(108,92,231,0.6)"},
        "label": {"fontSize": 18, "fontWeight": "bold", "color": "#EAF0F6"},
        "children": [
            {
                "name": "基本概念",
                "symbolSize": 20,
                "itemStyle": {"color": "#00D2FF", "borderColor": "#74B9FF", "borderWidth": 2},
                "children": [
                    {"name": "原函数", "symbolSize": 14, "itemStyle": {"color": "#55EFC4"},
                     "children": [
                        {"name": "定义：F'(x)=f(x)", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}},
                        {"name": "原函数存在定理", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}},
                        {"name": "原函数不唯一性", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}}
                     ]},
                    {"name": "不定积分定义", "symbolSize": 14, "itemStyle": {"color": "#55EFC4"},
                     "children": [
                        {"name": "∫f(x)dx = F(x)+C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}},
                        {"name": "微分与积分互逆", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}}
                     ]},
                    {"name": "几何意义", "symbolSize": 14, "itemStyle": {"color": "#55EFC4"},
                     "children": [
                        {"name": "积分曲线族", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}},
                        {"name": "竖直平移", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}}
                     ]},
                    {"name": "线性性质", "symbolSize": 14, "itemStyle": {"color": "#55EFC4"},
                     "children": [
                        {"name": "∫[af+bg]dx = a∫fdx + b∫gdx", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}}
                     ]}
                ]
            },
            {
                "name": "基本积分公式",
                "symbolSize": 20,
                "itemStyle": {"color": "#00D2FF", "borderColor": "#74B9FF", "borderWidth": 2},
                "children": [
                    {"name": "幂函数积分", "symbolSize": 14, "itemStyle": {"color": "#55EFC4"},
                     "children": [
                        {"name": "∫xⁿdx = xⁿ⁺¹/(n+1) + C (n≠-1)", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}},
                        {"name": "∫1/x dx = ln|x| + C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}}
                     ]},
                    {"name": "指数函数积分", "symbolSize": 14, "itemStyle": {"color": "#55EFC4"},
                     "children": [
                        {"name": "∫eˣdx = eˣ + C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}},
                        {"name": "∫aˣdx = aˣ/lna + C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}}
                     ]},
                    {"name": "三角函数积分", "symbolSize": 14, "itemStyle": {"color": "#55EFC4"},
                     "children": [
                        {"name": "∫sinx dx = -cosx + C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}},
                        {"name": "∫cosx dx = sinx + C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}},
                        {"name": "∫sec²x dx = tanx + C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}},
                        {"name": "∫csc²x dx = -cotx + C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}}
                     ]},
                    {"name": "反三角函数积分", "symbolSize": 14, "itemStyle": {"color": "#55EFC4"},
                     "children": [
                        {"name": "∫1/(1+x²)dx = arctanx + C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}},
                        {"name": "∫1/√(1-x²)dx = arcsinx + C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}}
                     ]},
                    {"name": "对数函数积分", "symbolSize": 14, "itemStyle": {"color": "#55EFC4"},
                     "children": [
                        {"name": "∫1/x dx = ln|x| + C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}}
                     ]},
                    {"name": "有理函数积分", "symbolSize": 14, "itemStyle": {"color": "#55EFC4"},
                     "children": [
                        {"name": "∫1/(a²+x²)dx = (1/a)arctan(x/a) + C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}},
                        {"name": "∫1/√(a²-x²)dx = arcsin(x/a) + C", "symbolSize": 10, "itemStyle": {"color": "#B2F2E3"}}
                     ]}
                ]
            },
            {
                "name": "凑微分法",
                "symbolSize": 20,
                "itemStyle": {"color": "#4CAF50", "borderColor": "#81C784", "borderWidth": 2},
                "children": [
                    {"name": "核心思想", "symbolSize": 14, "itemStyle": {"color": "#AED581"},
                     "children": [
                        {"name": "找导数关系", "symbolSize": 10, "itemStyle": {"color": "#Dcedc8"}},
                        {"name": "链式法则逆运算", "symbolSize": 10, "itemStyle": {"color": "#Dcedc8"}}
                     ]},
                    {"name": "适用场景", "symbolSize": 14, "itemStyle": {"color": "#AED581"},
                     "children": [
                        {"name": "f(ax+b) 型", "symbolSize": 10, "itemStyle": {"color": "#Dcedc8"}},
                        {"name": "xⁿ⁻¹·f(xⁿ) 型", "symbolSize": 10, "itemStyle": {"color": "#Dcedc8"}},
                        {"name": "eˣ·f(eˣ) 型", "symbolSize": 10, "itemStyle": {"color": "#Dcedc8"}},
                        {"name": "(1/x)·f(lnx) 型", "symbolSize": 10, "itemStyle": {"color": "#Dcedc8"}},
                        {"name": "cosx·f(sinx) 型", "symbolSize": 10, "itemStyle": {"color": "#Dcedc8"}}
                     ]},
                    {"name": "典型例题", "symbolSize": 14, "itemStyle": {"color": "#AED581"},
                     "children": [
                        {"name": "∫x·sin(x²)dx", "symbolSize": 10, "itemStyle": {"color": "#Dcedc8"}},
                        {"name": "∫(lnx)/x dx", "symbolSize": 10, "itemStyle": {"color": "#Dcedc8"}},
                        {"name": "∫eˣ·√(1+eˣ)dx", "symbolSize": 10, "itemStyle": {"color": "#Dcedc8"}}
                     ]},
                    {"name": "常见错误", "symbolSize": 14, "itemStyle": {"color": "#FF8A80"},
                     "children": [
                        {"name": "忘记补偿系数", "symbolSize": 10, "itemStyle": {"color": "#FFCDD2"}},
                        {"name": "看不出导数关系", "symbolSize": 10, "itemStyle": {"color": "#FFCDD2"}},
                        {"name": "用错基本积分公式", "symbolSize": 10, "itemStyle": {"color": "#FFCDD2"}}
                     ]}
                ]
            },
            {
                "name": "第二类换元法",
                "symbolSize": 20,
                "itemStyle": {"color": "#2196F3", "borderColor": "#64B5F6", "borderWidth": 2},
                "children": [
                    {"name": "三角代换", "symbolSize": 14, "itemStyle": {"color": "#90CAF9"},
                     "children": [
                        {"name": "√(a²-x²) → x=a·sint", "symbolSize": 10, "itemStyle": {"color": "#BBDEFB"}},
                        {"name": "√(a²+x²) → x=a·tant", "symbolSize": 10, "itemStyle": {"color": "#BBDEFB"}},
                        {"name": "√(x²-a²) → x=a·sect", "symbolSize": 10, "itemStyle": {"color": "#BBDEFB"}}
                     ]},
                    {"name": "根式代换", "symbolSize": 14, "itemStyle": {"color": "#90CAF9"},
                     "children": [
                        {"name": "√(ax+b) → t=√(ax+b)", "symbolSize": 10, "itemStyle": {"color": "#BBDEFB"}},
                        {"name": "ⁿ√(ax+b) → t=ⁿ√(ax+b)", "symbolSize": 10, "itemStyle": {"color": "#BBDEFB"}}
                     ]},
                    {"name": "倒代换", "symbolSize": 14, "itemStyle": {"color": "#90CAF9"},
                     "children": [
                        {"name": "x=1/t（分母次数高）", "symbolSize": 10, "itemStyle": {"color": "#BBDEFB"}}
                     ]},
                    {"name": "常见错误", "symbolSize": 14, "itemStyle": {"color": "#FF8A80"},
                     "children": [
                        {"name": "忘记替换dx", "symbolSize": 10, "itemStyle": {"color": "#FFCDD2"}},
                        {"name": "忘记代回原变量", "symbolSize": 10, "itemStyle": {"color": "#FFCDD2"}},
                        {"name": "辅助三角形画错", "symbolSize": 10, "itemStyle": {"color": "#FFCDD2"}}
                     ]}
                ]
            },
            {
                "name": "分部积分法",
                "symbolSize": 20,
                "itemStyle": {"color": "#FF9800", "borderColor": "#FFB74D", "borderWidth": 2},
                "children": [
                    {"name": "LIATE 原则", "symbolSize": 14, "itemStyle": {"color": "#FFCC80"},
                     "children": [
                        {"name": "L-对数", "symbolSize": 10, "itemStyle": {"color": "#FFE0B2"}},
                        {"name": "I-反三角", "symbolSize": 10, "itemStyle": {"color": "#FFE0B2"}},
                        {"name": "A-代数(幂)", "symbolSize": 10, "itemStyle": {"color": "#FFE0B2"}},
                        {"name": "T-三角", "symbolSize": 10, "itemStyle": {"color": "#FFE0B2"}},
                        {"name": "E-指数", "symbolSize": 10, "itemStyle": {"color": "#FFE0B2"}}
                     ]},
                    {"name": "循环积分", "symbolSize": 14, "itemStyle": {"color": "#FFCC80"},
                     "children": [
                        {"name": "∫eˣ·sinx dx", "symbolSize": 10, "itemStyle": {"color": "#FFE0B2"}},
                        {"name": "两次分部解方程", "symbolSize": 10, "itemStyle": {"color": "#FFE0B2"}}
                     ]},
                    {"name": "递推积分", "symbolSize": 14, "itemStyle": {"color": "#FFCC80"},
                     "children": [
                        {"name": "∫sinⁿx dx", "symbolSize": 10, "itemStyle": {"color": "#FFE0B2"}},
                        {"name": "∫cosⁿx dx", "symbolSize": 10, "itemStyle": {"color": "#FFE0B2"}},
                        {"name": "∫secⁿx dx", "symbolSize": 10, "itemStyle": {"color": "#FFE0B2"}}
                     ]},
                    {"name": "常见错误", "symbolSize": 14, "itemStyle": {"color": "#FF8A80"},
                     "children": [
                        {"name": "u/dv 选反", "symbolSize": 10, "itemStyle": {"color": "#FFCDD2"}},
                        {"name": "符号写错（应为减号）", "symbolSize": 10, "itemStyle": {"color": "#FFCDD2"}},
                        {"name": "循环后忘记解方程", "symbolSize": 10, "itemStyle": {"color": "#FFCDD2"}}
                     ]}
                ]
            },
            {
                "name": "有理函数积分",
                "symbolSize": 20,
                "itemStyle": {"color": "#E91E63", "borderColor": "#F06292", "borderWidth": 2},
                "children": [
                    {"name": "假分式处理", "symbolSize": 14, "itemStyle": {"color": "#F48FB1"},
                     "children": [
                        {"name": "多项式除法", "symbolSize": 10, "itemStyle": {"color": "#F8BBD0"}},
                        {"name": "化为：多项式+真分式", "symbolSize": 10, "itemStyle": {"color": "#F8BBD0"}}
                     ]},
                    {"name": "部分分式分解", "symbolSize": 14, "itemStyle": {"color": "#F48FB1"},
                     "children": [
                        {"name": "一次单因子 A/(x-a)", "symbolSize": 10, "itemStyle": {"color": "#F8BBD0"}},
                        {"name": "一次重因子 A₁/(x-a)+...", "symbolSize": 10, "itemStyle": {"color": "#F8BBD0"}},
                        {"name": "二次单因子 (Ax+B)/(x²+px+q)", "symbolSize": 10, "itemStyle": {"color": "#F8BBD0"}},
                        {"name": "二次重因子", "symbolSize": 10, "itemStyle": {"color": "#F8BBD0"}}
                     ]},
                    {"name": "待定系数法", "symbolSize": 14, "itemStyle": {"color": "#F48FB1"},
                     "children": [
                        {"name": "通分比较分子", "symbolSize": 10, "itemStyle": {"color": "#F8BBD0"}},
                        {"name": "赋值法求系数", "symbolSize": 10, "itemStyle": {"color": "#F8BBD0"}}
                     ]}
                ]
            },
            {
                "name": "三角函数有理式",
                "symbolSize": 20,
                "itemStyle": {"color": "#9C27B0", "borderColor": "#BA68C8", "borderWidth": 2},
                "children": [
                    {"name": "万能代换", "symbolSize": 14, "itemStyle": {"color": "#CE93D8"},
                     "children": [
                        {"name": "t=tan(x/2)", "symbolSize": 10, "itemStyle": {"color": "#E1BEE7"}},
                        {"name": "sinx=2t/(1+t²)", "symbolSize": 10, "itemStyle": {"color": "#E1BEE7"}},
                        {"name": "cosx=(1-t²)/(1+t²)", "symbolSize": 10, "itemStyle": {"color": "#E1BEE7"}},
                        {"name": "dx=2dt/(1+t²)", "symbolSize": 10, "itemStyle": {"color": "#E1BEE7"}}
                     ]},
                    {"name": "简化代换", "symbolSize": 14, "itemStyle": {"color": "#CE93D8"},
                     "children": [
                        {"name": "R(-sinx,cosx)=-R → t=cosx", "symbolSize": 10, "itemStyle": {"color": "#E1BEE7"}},
                        {"name": "R(sinx,-cosx)=-R → t=sinx", "symbolSize": 10, "itemStyle": {"color": "#E1BEE7"}},
                        {"name": "R(-sinx,-cosx)=R → t=tanx", "symbolSize": 10, "itemStyle": {"color": "#E1BEE7"}}
                     ]}
                ]
            },
            {
                "name": "常见错误诊断",
                "symbolSize": 20,
                "itemStyle": {"color": "#F44336", "borderColor": "#E57373", "borderWidth": 2},
                "children": [
                    {"name": "概念性错误", "symbolSize": 14, "itemStyle": {"color": "#FFCDD2"},
                     "children": [
                        {"name": "忘记加积分常数C", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}},
                        {"name": "混淆不定积分与定积分", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}},
                        {"name": "认为所有函数都可初等积分", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}},
                        {"name": "不理解微分号d的含义", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}}
                     ]},
                    {"name": "方法选择错误", "symbolSize": 14, "itemStyle": {"color": "#FFCDD2"},
                     "children": [
                        {"name": "凑微分题误选分部积分", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}},
                        {"name": "分部积分题误选凑微分", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}},
                        {"name": "三角代换题误选根式代换", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}},
                        {"name": "简单根式题用三角代换", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}}
                     ]},
                    {"name": "计算错误", "symbolSize": 14, "itemStyle": {"color": "#FFCDD2"},
                     "children": [
                        {"name": "忘记补偿系数", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}},
                        {"name": "系数补偿算反", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}},
                        {"name": "用错基本积分公式", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}},
                        {"name": "换元后忘记替换dx", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}},
                        {"name": "辅助三角形画错", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}},
                        {"name": "分部积分符号写错", "symbolSize": 10, "itemStyle": {"color": "#FFEBEE"}}
                     ]}
                ]
            },
            {
                "name": "综合题库",
                "symbolSize": 20,
                "itemStyle": {"color": "#00BCD4", "borderColor": "#4DD0E1", "borderWidth": 2},
                "children": [
                    {"name": "辨识训练", "symbolSize": 14, "itemStyle": {"color": "#80DEEA"},
                     "children": [
                        {"name": "10道方法辨识题", "symbolSize": 10, "itemStyle": {"color": "#B2EBF2"}},
                        {"name": "判断积分方法", "symbolSize": 10, "itemStyle": {"color": "#B2EBF2"}}
                     ]},
                    {"name": "计算训练", "symbolSize": 14, "itemStyle": {"color": "#80DEEA"},
                     "children": [
                        {"name": "10道完整计算题", "symbolSize": 10, "itemStyle": {"color": "#B2EBF2"}},
                        {"name": "方法提示+分步计算", "symbolSize": 10, "itemStyle": {"color": "#B2EBF2"}}
                     ]},
                    {"name": "混合挑战", "symbolSize": 14, "itemStyle": {"color": "#80DEEA"},
                     "children": [
                        {"name": "5道综合挑战题", "symbolSize": 10, "itemStyle": {"color": "#B2EBF2"}},
                        {"name": "无提示独立完成", "symbolSize": 10, "itemStyle": {"color": "#B2EBF2"}}
                     ]}
                ]
            }
        ]
    }
]


# ==================== 页面渲染：知识图谱 ====================
def render_knowledge_graph():
    st.title("🧠 不定积分知识图谱")
    st.caption("💡 点击节点展开/收缩 · 悬停高亮路径 · 滚轮缩放 · 拖拽平移")

    import json
    graph_json = json.dumps(KNOWLEDGE_GRAPH_DATA, ensure_ascii=False)

    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
        <style>
            body, html {{ margin: 0; padding: 0; width: 100%; height: 100%; background: #0B0E14; overflow: hidden; }}
            #graph-container {{ width: 100%; height: 700px; }}
        </style>
    </head>
    <body>
        <div id="graph-container"></div>
        <script>
            var chart = echarts.init(document.getElementById('graph-container'), null, {{ renderer: 'canvas' }});
            var data = {graph_json};

            var option = {{
                backgroundColor: '#0B0E14',
                tooltip: {{
                    trigger: 'item',
                    triggerOn: 'mousemove',
                    backgroundColor: '#1A1F2B',
                    borderColor: 'rgba(108,92,231,0.3)',
                    borderWidth: 1,
                    textStyle: {{ color: '#EAF0F6' }}
                }},
                series: [{{
                    type: 'tree',
                    data: data,
                    top: '5%',
                    left: '8%',
                    bottom: '5%',
                    right: '15%',
                    symbol: 'roundRect',
                    symbolSize: function(value, params) {{
                        return params.data.symbolSize || 14;
                    }},
                    initialTreeDepth: 2,
                    label: {{
                        position: 'left',
                        verticalAlign: 'middle',
                        align: 'right',
                        fontSize: 13,
                        color: '#EAF0F6',
                        fontFamily: 'Microsoft YaHei'
                    }},
                    leaves: {{
                        label: {{
                            position: 'right',
                            verticalAlign: 'middle',
                            align: 'left',
                            fontSize: 12,
                            color: '#B8C4CE'
                        }}
                    }},
                    emphasis: {{
                        focus: 'descendant',
                        itemStyle: {{
                            shadowBlur: 25,
                            shadowColor: 'rgba(108,92,231,0.9)'
                        }}
                    }},
                    expandAndCollapse: true,
                    animationDuration: 1000,
                    animationDurationUpdate: 800,
                    animationEasing: 'elasticOut',
                    animationEasingUpdate: 'cubicOut',
                    lineStyle: {{
                        color: function(params) {{
                            var colors = ['#6C5CE7', '#00D2FF', '#4CAF50', '#2196F3', '#FF9800', '#E91E63', '#9C27B0', '#F44336', '#00BCD4'];
                            return colors[params.dataIndex % colors.length];
                        }},
                        width: 2,
                        curveness: 0.5
                    }}
                }}]
            }};

            chart.setOption(option);
            window.addEventListener('resize', function() {{ chart.resize(); }});
        </script>
    </body>
    </html>
    """

    components.html(html_code, height=720, scrolling=False)

    # 图例说明
    st.divider()
    cols = st.columns(5)
    with cols[0]:
        st.markdown("<div style='display:flex;align-items:center;gap:8px'><span style='width:16px;height:16px;border-radius:4px;background:#6C5CE7;display:inline-block'></span><span style='color:#B8C4CE;font-size:13px'>根节点</span></div>", unsafe_allow_html=True)
    with cols[1]:
        st.markdown("<div style='display:flex;align-items:center;gap:8px'><span style='width:16px;height:16px;border-radius:4px;background:#00D2FF;display:inline-block'></span><span style='color:#B8C4CE;font-size:13px'>基础概念</span></div>", unsafe_allow_html=True)
    with cols[2]:
        st.markdown("<div style='display:flex;align-items:center;gap:8px'><span style='width:16px;height:16px;border-radius:4px;background:#4CAF50;display:inline-block'></span><span style='color:#B8C4CE;font-size:13px'>核心方法</span></div>", unsafe_allow_html=True)
    with cols[3]:
        st.markdown("<div style='display:flex;align-items:center;gap:8px'><span style='width:16px;height:16px;border-radius:4px;background:#FF8A80;display:inline-block'></span><span style='color:#B8C4CE;font-size:13px'>常见错误</span></div>", unsafe_allow_html=True)
    with cols[4]:
        st.markdown("<div style='display:flex;align-items:center;gap:8px'><span style='width:16px;height:16px;border-radius:4px;background:#00BCD4;display:inline-block'></span><span style='color:#B8C4CE;font-size:13px'>综合训练</span></div>", unsafe_allow_html=True)

    # 导航
    st.divider()
    if st.button("🏠 返回主页", use_container_width=True):
        st.session_state.page = "home"
        st.rerun()


# ==================== 侧边栏（全局导航）====================
def render_sidebar():
    with st.sidebar:
        st.header("📐 不定积分助手")
        nav_cols = st.columns(2)
        with nav_cols[0]:
            if st.button("🏠 主页", use_container_width=True):
                st.session_state.page = "home"
                st.rerun()
        with nav_cols[1]:
            if st.button("💬 学习", use_container_width=True):
                st.session_state.page = "chat"
                st.rerun()

        st.divider()
        c1, c2 = st.columns(2)
        with c1:
            if st.button("🧠 图谱", use_container_width=True):
                st.session_state.page = "graph"
                st.rerun()
        with c2:
            if st.button("🤖 答疑", use_container_width=True):
                st.session_state.page = "ai_qa"
                st.rerun()

        c3, c4 = st.columns(2)
        with c3:
            if st.button("⭐ 收藏", use_container_width=True):
                st.session_state.page = "favorites"
                st.rerun()
        with c4:
            if st.button("🧩 题库", use_container_width=True):
                st.session_state.page = "home"
                st.rerun()

        st.divider()
        st.subheader("📚 知识库目录")
        for key, ch in CHAPTERS.items():
            is_active = (st.session_state.page == "knowledge" and st.session_state.knowledge_topic == key)
            btn_type = "primary" if is_active else "secondary"
            if st.button(f"{ch['icon']} {ch['name']}", key=f"nav_{key}", use_container_width=True, type=btn_type):
                st.session_state.page = "knowledge"
                st.session_state.knowledge_topic = key
                st.rerun()


# ==================== 页面配置与主入口 ====================
st.set_page_config(page_title="不定积分学习助手", page_icon="📐", layout="wide")

# 黑板风主题微调
st.markdown("""
<style>
    /* 全局背景 */
    .stApp {
        background: #0B0E14;
    }
    /* 主内容区 */
    .main .block-container {
        background: #13171F;
        border-radius: 16px;
        padding: 2rem;
        border: 1px solid rgba(108,92,231,0.08);
    }
    /* 侧边栏 */
    [data-testid="stSidebar"] {
        background: #0D1117;
        border-right: 1px solid rgba(108,92,231,0.1);
    }
    /* 按钮 */
    .stButton>button {
        border-radius: 10px;
        transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
        font-weight: 500;
        border: 1px solid rgba(108,92,231,0.2);
    }
    .stButton>button:hover {
        transform: translateY(-2px) scale(1.02);
        box-shadow: 0 6px 20px rgba(108,92,231,0.25);
        border-color: rgba(108,92,231,0.5);
    }
    .stButton>button:active {
        transform: translateY(0) scale(0.98);
    }
    /* 主要按钮 */
    .stButton>button[kind="primary"] {
        background: #6C5CE7;
        border: none;
    }
    .stButton>button[kind="primary"]:hover {
        background: #7B6CF0;
        box-shadow: 0 6px 20px rgba(108,92,231,0.4);
    }
    /* 聊天消息 */
    .stChatMessage {
        background: #1A1F2B;
        border-radius: 14px;
        padding: 14px;
        margin: 10px 0;
        border: 1px solid rgba(108,92,231,0.1);
    }
    /* 卡片容器 */
    [data-testid="stContainer"] {
        border-radius: 12px;
    }
    /* 折叠面板 */
    .streamlit-expanderHeader {
        background: #1A1F2B;
        border-radius: 10px;
        border: 1px solid rgba(108,92,231,0.1);
    }
    .streamlit-expanderContent {
        background: #13171F;
        border-radius: 0 0 10px 10px;
    }
    /* 标签页 */
    .stTabs [data-baseweb="tab-list"] {
        background: #1A1F2B;
        border-radius: 10px;
        padding: 4px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px;
    }
    /* 信息框 */
    .stAlert {
        border-radius: 12px;
        border: 1px solid rgba(108,92,231,0.15);
    }
    /* 标题发光 */
    h1, h2, h3 {
        color: #EAF0F6;
    }
    h1 {
        text-shadow: 0 0 20px rgba(108,92,231,0.15);
    }
    /* 文字颜色 */
    p, li, span {
        color: #B8C4CE;
    }
    /* 公式区域 */
    .katex-display {
        background: #0D1117;
        border-radius: 10px;
        padding: 12px;
        border: 1px solid rgba(108,92,231,0.1);
    }
    /* 进度条 */
    .stProgress > div > div {
        background: #6C5CE7;
        border-radius: 4px;
    }
</style>
""", unsafe_allow_html=True)



# ==================== AI 答疑页面 ====================
def render_ai_qa():
    st.title("🤖 AI 智能答疑")
    st.info("输入任意一道不定积分题目，AI 将为你分析：知识点 → 方法选择 → 详细思路 → 正确答案")

    for msg in st.session_state.ai_qa_messages:
        role = msg["role"]
        content = msg["content"]
        if role == "user":
            with st.chat_message("user"):
                st.markdown(preprocess_latex(content))
        else:
            with st.chat_message("assistant"):
                st.markdown(preprocess_latex(content))

    user_question = st.chat_input("输入你的积分题目（支持文字或LaTeX）...")
    if user_question:
        st.session_state.ai_qa_messages.append({"role": "user", "content": user_question})

        system_prompt = """你是一名高等数学专家，专门解答不定积分题目。

学生可能输入任意一道不定积分题（可能是文字描述或LaTeX），这道题不一定在已有的知识库中，请你独立分析并解答。

请严格按以下格式回答：

**1. 相关知识点**
- 这道题涉及哪些知识点？简要列出。

**2. 方法选择**
- 这道题应该用什么积分方法？为什么？（凑微分/换元/分部/直接公式等）
- 如果被积函数有什么特征，说明选择该方法的依据。

**3. 详细解题思路**
- 给出完整的解题步骤，每一步说明理由。
- 如果涉及换元，说明令什么等于什么。
- 如果涉及分部积分，说明u和dv怎么选。
- 中间计算过程要详细，不要跳步。

**4. 正确答案**
- 给出最终答案（必须包含 +C）。
- 可以用求导验证答案是否正确。

注意：
- 如果题目本身有误或无法积分（如初等函数不可积），请说明。
- 如果题目有多种解法，优先给出最简洁的方法。
- 所有数学公式用 LaTeX 格式输出。
- 回答尽量详细，但要条理清晰。"""

        with st.spinner("AI 正在分析题目..."):
            # 多轮对话：携带最近 10 条历史上下文
            history = st.session_state.ai_qa_messages[-10:]
            messages_for_api = [{"role": m["role"], "content": m["content"]} for m in history]
            reply = call_deepseek_api(messages_for_api, system_prompt=system_prompt)

        st.session_state.ai_qa_messages.append({"role": "assistant", "content": reply})
        st.rerun()

    if st.session_state.ai_qa_messages:
        st.divider()
        c1, c2 = st.columns(2)
        with c1:
            if st.button("🗑️ 清空对话", use_container_width=True):
                st.session_state.ai_qa_messages = []
                st.rerun()
        with c2:
            if st.button("🏠 返回主页", use_container_width=True):
                st.session_state.page = "home"
                st.rerun()
    else:
        st.divider()
        if st.button("🏠 返回主页", use_container_width=True):
            st.session_state.page = "home"
            st.rerun()


# ==================== 收藏夹页面 ====================
def render_favorites():
    st.title("⭐ 我的收藏夹")
    favs = st.session_state.favorites

    if not favs:
        st.info("暂无收藏题目。去综合题库点击 ☆ 即可收藏！")
        if st.button("🏠 返回主页", use_container_width=True):
            st.session_state.page = "home"
            st.rerun()
        return

    st.caption(f"共收藏 {len(favs)} 道题")

    category_names = {"identify": "🔍 辨识训练", "calculate": "✏️ 计算训练", "challenge": "🏆 混合挑战"}

    for i, f in enumerate(reversed(favs)):
        actual_idx = len(favs) - 1 - i
        cat_name = category_names.get(f.get("category", ""), "📚 其他")
        with st.container(border=True):
            c1, c2 = st.columns([5, 1])
            with c1:
                st.caption(f"{cat_name} · 第 {f.get('no', '?')} 题")
                st.latex(f["problem"])
                st.success("✅ 答案：")
                ans = f.get("method", f.get("answer", ""))
                if ans:
                    if "\\" in ans:
                        st.latex(ans)
                    else:
                        st.markdown(f"**{ans}**")
            with c2:
                if st.button("🗑️ 移除", key=f"remove_fav_{actual_idx}", use_container_width=True):
                    st.session_state.favorites.pop(actual_idx)
                    st.rerun()

    st.divider()
    if st.button("🏠 返回主页", use_container_width=True):
        st.session_state.page = "home"
        st.rerun()

# ==================== 主入口 ====================
init_session_state()
render_sidebar()

page = st.session_state.page
if page == "home":
    render_home()
elif page == "knowledge":
    render_knowledge(st.session_state.knowledge_topic)
elif page == "chat":
    render_chat()
elif page == "graph":
    render_knowledge_graph()
elif page == "ai_qa":
    render_ai_qa()
elif page == "favorites":
    render_favorites()
