import json
import re


def extract_json_from_text(text: str) -> dict:
    """
    从 LLM 返回的文本中提取 JSON 对象（增强版）
    """
    if not text:
        return {}

    # 1. 尝试直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 2. 尝试提取 ```json 代码块
    match = re.search(r'```json\s*(.*?)\s*```', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # 3. 尝试提取 ``` 代码块（无语言标记）
    match = re.search(r'```\s*(.*?)\s*```', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # 4. 尝试查找第一个 { 和最后一个 }
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and start < end:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass

    # 5. 尝试修复常见 JSON 错误（缺少引号、逗号等）
    try:
        # 修复键名缺少引号
        fixed_text = re.sub(r'(\w+):', r'"\1":', text[start:end + 1])
        return json.loads(fixed_text)
    except:
        pass

    # 6. 记录原始输出以便调试
    print(f"[JSON Parser] 无法解析的原始内容:\n{text[:500]}...")

    return {}
