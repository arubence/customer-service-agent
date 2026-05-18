"""
客服知识库 Agent - 后端服务
基于 RAG + 长链推理的智能客服系统
"""

import json
import os
import re
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import anthropic

# ========== 知识库数据 ==========
KNOWLEDGE_BASE = {
    "faq": [
        {
            "id": "faq_001",
            "category": "账户问题",
            "question": "如何重置密码？",
            "answer": "您可以通过以下步骤重置密码：1. 点击登录页面的"忘记密码"；2. 输入注册邮箱；3. 查收重置邮件（5分钟内）；4. 点击链接设置新密码。如未收到邮件，请检查垃圾箱或联系客服。"
        },
        {
            "id": "faq_002",
            "category": "账户问题",
            "question": "如何修改绑定的手机号？",
            "answer": "修改手机号需要身份验证：1. 登录账户进入"个人设置"；2. 点击"安全设置" > "手机号管理"；3. 验证当前手机号收到的验证码；4. 输入新手机号并验证。如原手机号无法使用，请提供身份证件联系人工客服。"
        },
        {
            "id": "faq_003",
            "category": "订单问题",
            "question": "订单可以修改吗？",
            "answer": "订单在未发货前可以修改地址和联系方式。已发货订单无法修改。修改方式：订单详情页 > 申请修改。注意：每笔订单仅可修改一次，修改后需重新确认。"
        },
        {
            "id": "faq_004",
            "category": "订单问题",
            "question": "如何取消订单并退款？",
            "answer": "未发货订单可直接取消：订单详情 > 取消订单。退款将在3-5个工作日退回原支付方式。已发货订单需签收后申请退货退款，运费由责任方承担。"
        },
        {
            "id": "faq_005",
            "category": "支付问题",
            "question": "支持哪些支付方式？",
            "answer": "目前支持：微信支付、支付宝、银行卡（借记卡/信用卡）、花呗分期。企业客户还支持对公转账（需提前联系商务）。所有支付均通过加密通道处理，安全可靠。"
        },
        {
            "id": "faq_006",
            "category": "支付问题",
            "question": "付款后多久能收到商品/服务？",
            "answer": "实物商品：付款后1-2个工作日发货，预计3-7天送达（偏远地区除外）。虚拟服务/数字产品：付款后即时激活，可在账户中查看。"
        },
        {
            "id": "faq_007",
            "category": "售后服务",
            "question": "商品有质量问题怎么办？",
            "answer": "收到商品7天内发现质量问题，可申请免费退换：1. 拍摄质量问题照片/视频；2. 订单详情页申请售后；3. 选择"质量问题"并上传凭证；4. 审核通过后免费上门取件。15天内可申请换货，30天内可申请退款。"
        },
        {
            "id": "faq_008",
            "category": "账户问题",
            "question": "账户被封禁怎么处理？",
            "answer": "账户封禁通常因违反用户协议。您可以：1. 查看封禁通知邮件了解原因；2. 如认为误封，可通过申诉通道提交说明；3. 申诉处理时间为3个工作日；4. 申诉成功后账户将恢复正常。"
        },
        {
            "id": "faq_009",
            "category": "售后服务",
            "question": "如何开具发票？",
            "answer": "支持电子发票和纸质发票：电子发票：订单完成后在"我的订单">"申请发票"中自助开具，即时获取；纸质发票：下单时选择纸质发票并填写信息，随商品寄出。企业增值税专用发票需提前提供税务信息。"
        },
        {
            "id": "faq_010",
            "category": "会员权益",
            "question": "会员有什么权益？",
            "answer": "会员分为普通会员、银卡、金卡、黑卡四级：普通会员：享受9.5折优惠；银卡（消费满500元）：9折+优先客服；金卡（消费满2000元）：8.5折+专属客服+生日礼品；黑卡（邀请制）：8折+专属顾问+优先体验新品。"
        }
    ],
    "contracts": [
        {
            "id": "contract_001",
            "title": "退换货政策",
            "content": "根据《消费者权益保护法》，本平台保障消费者7天无理由退货权利。退货商品须保持原包装完好，不影响二次销售。以下商品不支持无理由退货：定制商品、数字内容、生鲜食品、已拆封的个人卫生用品。"
        },
        {
            "id": "contract_002",
            "title": "隐私政策摘要",
            "content": "我们收集的信息：账户信息、交易记录、设备信息、使用日志。信息用途：提供服务、改善体验、风险控制、法律合规。信息共享：不向第三方出售个人信息，合作方须签署保密协议。用户权利：可随时申请查阅、更正、删除个人信息。"
        },
        {
            "id": "contract_003",
            "title": "服务等级协议（SLA）",
            "content": "系统可用性承诺：99.9%/月（计划维护除外）。客服响应时间：在线客服工作时间内5分钟响应，非工作时间24小时内响应。投诉处理：7个工作日内完成处理并回复。如未达到SLA标准，用户可申请相应补偿。"
        }
    ],
    "history_cases": [
        {
            "id": "case_001",
            "issue": "用户反映支付成功但订单未生成",
            "resolution": "核查支付记录后确认款项到账，系统延迟导致订单未同步。手动触发订单生成，并赠送优惠券作为补偿。",
            "category": "支付问题"
        },
        {
            "id": "case_002",
            "issue": "用户收到错误商品",
            "resolution": "道歉并安排免费上门取件，优先补发正确商品，全额退还运费，赠送50元补偿券。",
            "category": "售后服务"
        }
    ]
}

def search_knowledge_base(query: str) -> list:
    """简单关键词检索知识库"""
    results = []
    query_lower = query.lower()
    
    keywords = re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z]+', query_lower)
    
    for item in KNOWLEDGE_BASE["faq"]:
        score = 0
        text = (item["question"] + item["answer"] + item["category"]).lower()
        for kw in keywords:
            if kw in text:
                score += 2
        if score > 0:
            results.append({"type": "FAQ", "score": score, "data": item})
    
    for item in KNOWLEDGE_BASE["contracts"]:
        score = 0
        text = (item["title"] + item["content"]).lower()
        for kw in keywords:
            if kw in text:
                score += 1
        if score > 0:
            results.append({"type": "政策条款", "score": score, "data": item})
    
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:5]

def build_context(search_results: list) -> str:
    """构建检索上下文"""
    if not search_results:
        return "知识库中未找到直接相关内容。"
    
    context_parts = []
    for r in search_results:
        if r["type"] == "FAQ":
            d = r["data"]
            context_parts.append(f"【FAQ - {d['category']}】\nQ: {d['question']}\nA: {d['answer']}")
        elif r["type"] == "政策条款":
            d = r["data"]
            context_parts.append(f"【政策条款 - {d['title']}】\n{d['content']}")
    
    return "\n\n".join(context_parts)

def get_agent_response(user_message: str, conversation_history: list) -> dict:
    """调用 Claude Agent 生成回复"""
    client = anthropic.Anthropic()
    
    # 检索相关知识
    search_results = search_knowledge_base(user_message)
    context = build_context(search_results)
    
    system_prompt = f"""你是一名专业、友好的智能客服助手。你的职责是基于知识库内容准确解答用户问题。

## 知识库检索结果
{context}

## 工作原则
1. 优先使用知识库中的信息回答，保证准确性
2. 回答要简洁清晰，使用数字/符号列表提高可读性
3. 如问题复杂或知识库无法覆盖，主动说明并建议转人工客服
4. 保持专业礼貌的语气，称呼用户为"您"
5. 如需升级处理，说明升级原因和预计等待时间

## 升级判断标准
以下情况需转人工：账户安全事件、金额争议超过500元、涉及法律纠纷、用户明确要求、连续3次未能解决问题

在回答末尾，如果判断需要转人工，请添加：[需要转人工: true]
如果问题已解决，请添加：[问题已解决: true]
"""
    
    messages = conversation_history + [{"role": "user", "content": user_message}]
    
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1000,
        system=system_prompt,
        messages=messages
    )
    
    reply_text = response.content[0].text
    
    # 解析标记
    needs_human = "[需要转人工: true]" in reply_text
    is_resolved = "[问题已解决: true]" in reply_text
    
    # 清理标记
    clean_reply = reply_text.replace("[需要转人工: true]", "").replace("[问题已解决: true]", "").strip()
    
    # 统计 token
    input_tokens = response.usage.input_tokens
    output_tokens = response.usage.output_tokens
    
    return {
        "reply": clean_reply,
        "needs_human": needs_human,
        "is_resolved": is_resolved,
        "sources": [r["type"] + ": " + (r["data"].get("question") or r["data"].get("title", "")) for r in search_results[:3]],
        "tokens": {
            "input": input_tokens,
            "output": output_tokens,
            "total": input_tokens + output_tokens
        }
    }

class AgentHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"[{self.address_string()}] {format % args}")
    
    def send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_cors_headers()
        self.end_headers()
    
    def do_GET(self):
        parsed = urlparse(self.path)
        
        if parsed.path == "/api/knowledge":
            # 返回知识库统计
            data = {
                "faq_count": len(KNOWLEDGE_BASE["faq"]),
                "contract_count": len(KNOWLEDGE_BASE["contracts"]),
                "case_count": len(KNOWLEDGE_BASE["history_cases"]),
                "categories": list(set(item["category"] for item in KNOWLEDGE_BASE["faq"]))
            }
            self._send_json(200, data)
        elif parsed.path == "/health":
            self._send_json(200, {"status": "ok", "service": "客服知识库 Agent"})
        else:
            self._send_json(404, {"error": "Not found"})
    
    def do_POST(self):
        parsed = urlparse(self.path)
        
        if parsed.path == "/api/chat":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length)
            
            try:
                payload = json.loads(body)
                user_message = payload.get("message", "").strip()
                history = payload.get("history", [])
                
                if not user_message:
                    self._send_json(400, {"error": "消息不能为空"})
                    return
                
                result = get_agent_response(user_message, history)
                self._send_json(200, result)
                
            except Exception as e:
                print(f"Error: {e}")
                self._send_json(500, {"error": f"服务异常: {str(e)}"})
        else:
            self._send_json(404, {"error": "Not found"})
    
    def _send_json(self, status: int, data: dict):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_cors_headers()
        self.end_headers()
        self.wfile.write(body)

def run_server(port=8765):
    server = HTTPServer(("0.0.0.0", port), AgentHandler)
    print(f"✅ 客服 Agent 后端启动成功: http://localhost:{port}")
    print(f"📚 知识库: {len(KNOWLEDGE_BASE['faq'])} 条FAQ, {len(KNOWLEDGE_BASE['contracts'])} 条政策")
    server.serve_forever()

if __name__ == "__main__":
    run_server()
