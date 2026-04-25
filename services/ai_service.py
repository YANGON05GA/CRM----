"""
AI服务 - 调用阿里云DashScope API进行PO解析
"""
import httpx
import json
from config import AI_API_URL, AI_API_KEY, AI_MODEL


async def parse_po_document(po_content: str) -> dict:
    """
    解析PO文档内容，提取订单信息

    Args:
        po_content: PO文档的文本内容

    Returns:
        dict: 解析结果，包含提取的字段和置信度
    """
    system_prompt = """你是一个专业的采购订单(PO)文档解析助手。请从用户提供的PO文档内容中提取以下信息：

1. 客户信息：
   - customer_name: 客户公司名称
   - contact_person: 联系人姓名
   - contact_email: 联系人邮箱
   - contact_phone: 联系人电话
   - delivery_address: 送货地址

2. 订单信息：
   - po_number: PO单号
   - order_date: 订单日期 (YYYY-MM-DD格式)
   - delivery_date: 要求交货日期 (YYYY-MM-DD格式)
   - payment_terms: 付款条款

3. 产品明细 (items数组)：
   - product_name: 产品名称
   - sku: 产品编号 (如果有)
   - quantity: 数量
   - unit_price: 单价
   - amount: 金额

4. 总计：
   - total_amount: 总金额
   - currency: 币种

请以JSON格式返回结果，包含以下字段：
{
    "success": true/false,
    "data": {
        "customer_name": "提取的客户名称",
        "contact_person": "提取的联系人",
        "contact_email": "提取的邮箱",
        "contact_phone": "提取的电话",
        "delivery_address": "提取的地址",
        "po_number": "PO单号",
        "order_date": "订单日期",
        "delivery_date": "交货日期",
        "payment_terms": "付款条款",
        "items": [
            {
                "product_name": "产品名",
                "sku": "编号",
                "quantity": 数量,
                "unit_price": 单价,
                "amount": 金额
            }
        ],
        "total_amount": 总金额,
        "currency": "币种"
    },
    "confidence": {
        "customer_name": 0.95,
        "total_amount": 0.99,
        ...
    },
    "message": "解析说明或错误信息"
}

如果某个字段无法从文档中提取，请将值设为null，并在confidence中将该字段的置信度设为较低值。
置信度范围: 0.0-1.0
- 0.9-1.0: 高置信度，数据准确
- 0.7-0.9: 中置信度，建议人工确认
- 0.0-0.7: 低置信度，必须人工确认
"""

    headers = {
        "Authorization": f"Bearer {AI_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": AI_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"请解析以下PO文档内容：\n\n{po_content}"}
        ],
        "temperature": 0.1,
        "max_tokens": 2000
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(AI_API_URL, headers=headers, json=payload)
            response.raise_for_status()
            result = response.json()

            # 提取AI返回的内容
            content = result.get("choices", [{}])[0].get("message", {}).get("content", "")

            # 尝试解析JSON
            try:
                # 查找JSON部分
                start_idx = content.find("{")
                end_idx = content.rfind("}") + 1
                if start_idx != -1 and end_idx > start_idx:
                    json_str = content[start_idx:end_idx]
                    parsed_result = json.loads(json_str)
                    return parsed_result
                else:
                    return {
                        "success": False,
                        "data": None,
                        "confidence": {},
                        "message": "无法从AI响应中提取JSON"
                    }
            except json.JSONDecodeError:
                return {
                    "success": False,
                    "data": None,
                    "confidence": {},
                    "message": f"JSON解析失败: {content[:200]}"
                }

    except httpx.HTTPError as e:
        return {
            "success": False,
            "data": None,
            "confidence": {},
            "message": f"API调用失败: {str(e)}"
        }
    except Exception as e:
        return {
            "success": False,
            "data": None,
            "confidence": {},
            "message": f"未知错误: {str(e)}"
        }


def generate_po_example() -> str:
    """生成一个PO文档示例"""
    return """
PURCHASE ORDER

PO Number: PO-2026-0422
Date: April 22, 2026

FROM:
ABC Medical Supplies Ltd.
123 Medical Drive
New York, NY 10001
USA
Contact: John Smith
Email: john@abcmedical.com
Phone: +1-212-555-1234

SHIP TO:
ABC Medical Supplies Ltd.
123 Medical Drive
New York, NY 10001
USA

BILL TO:
ABC Medical Supplies Ltd.
123 Medical Drive
New York, NY 10001
USA

DELIVERY DATE: May 22, 2026
PAYMENT TERMS: Net 30 Days

ORDER DETAILS:

| Item No. | Description                | SKU      | Qty  | Unit Price | Amount    |
|----------|---------------------------|----------|------|------------|-----------|
| 1        | COVID-19 Antigen Test Kit | IVD-R001 | 200  | $25.00     | $5,000.00 |
| 2        | Flu A+B Test Kit          | IVD-R002 | 100  | $15.00     | $1,500.00 |
| 3        | Portable PCR Analyzer     | IVD-I001 | 2    | $5,000.00  | $10,000.00|

SUBTOTAL: $16,500.00
SHIPPING: $500.00
TOTAL: $17,000.00 USD

Authorized By: John Smith
Title: Procurement Manager
Signature: _________________

Thank you for your business!
"""


async def chat_with_ai(message: str, context: str = "") -> str:
    """
    通用AI对话接口

    Args:
        message: 用户消息
        context: 上下文信息

    Returns:
        str: AI回复
    """
    headers = {
        "Authorization": f"Bearer {AI_API_KEY}",
        "Content-Type": "application/json"
    }

    messages = []
    if context:
        messages.append({"role": "system", "content": context})
    messages.append({"role": "user", "content": message})

    payload = {
        "model": AI_MODEL,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 1000
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(AI_API_URL, headers=headers, json=payload)
            response.raise_for_status()
            result = response.json()
            return result.get("choices", [{}])[0].get("message", {}).get("content", "")
    except Exception as e:
        return f"AI服务暂时不可用: {str(e)}"
