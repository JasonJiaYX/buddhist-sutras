import json
import os
import random
import sys
import time
import subprocess
import urllib.request
import urllib.parse

CHAT_ID = "oc_970147fb612574bbb9781cd461bf24c4"

# Available classics JSON files in data/
CLASSICS_FILES = [
    "daodejing.json", "taishang.json", "qingjingjing.json", 
    "lunyu.json", "zhong-yong.json", "liaofan.json", 
    "yinzhiwen.json", "xin-jing.json", "jingang-jing.json", 
    "pumen-pin.json", "yijing.json", "zhuangzi.json", "tanjing.json",
    "chuanxilu.json"
]

# Authoritative masters mapping for each book to avoid bias
BOOK_MASTERS = {
    "daodejing.json": "王弼、河上公、陈鼓应等道家注疏宗师",
    "qingjingjing.json": "葛洪、杜光庭、混然子等历代道教科仪与内丹大师",
    "taishang.json": "惠吉、印光大师等积德行善与因果劝善大师",
    "yinzhiwen.json": "印光大师、净空法师等修身立德与善恶因果阐释名家",
    "liaofan.json": "袁了凡原作本意、印光大师、弘一大师等命自我立、积善改过之修身大师",
    "lunyu.json": "朱熹（四书章句集注）、钱穆（论语新解）、何晏、程颐程颢等儒家理学与心学宗师",
    "zhong-yong.json": "朱熹、子思、王阳明（致良知）等儒家心性之学宗师",
    "xin-jing.json": "玄奘法师、六祖慧能、印顺导师、圣严法师等禅宗与大乘般若空性宗师",
    "jingang-jing.json": "鸠摩罗什、六祖慧能（金刚经口诀）、傅大士、昭明太子等金刚般若要义宗师",
    "pumen-pin.json": "竺法护、鸠摩罗什、印光大师、太虚大师等观音普门圆通与慈悲度生法门大师",
    "yijing.json": "王弼、程颐（伊川易传）、朱熹（周易本义）、南怀瑾（易经杂说）等易经象数与义理宗师",
    "zhuangzi.json": "郭象（庄子注）、成玄英（庄子疏）、陈鼓应（庄子今注今译）、南怀瑾（庄子諵譁）等庄子逍遥义理与玄学宗师",
    "tanjing.json": "六祖惠能、憨山大师（坛经直解）、南怀瑾（如何修证佛法）、圣严法师等禅宗心地法门与直指见性宗师",
    "chuanxilu.json": "王阳明（传习录、大学问）、钱德洪、徐爱、南怀瑾等阳明心学与知行合一宗师"
}

def load_gemini_api_key():
    # 1. Check environment variable
    api_key = os.environ.get("GEMINI_API_KEY")
    if api_key:
        return api_key
    # 2. Check local config.json in buddhist-sutras
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, "config.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
                api_key = config.get("GEMINI_API_KEY")
                if api_key:
                    return api_key
        except Exception:
            pass
    # 3. Check config.json in sibling ai_news_pusher
    pusher_config = os.path.join(os.path.dirname(script_dir), "ai_news_pusher", "config.json")
    if os.path.exists(pusher_config):
        try:
            with open(pusher_config, "r", encoding="utf-8") as f:
                config = json.load(f)
                api_key = config.get("GEMINI_API_KEY")
                if api_key:
                    return api_key
        except Exception:
            pass
    return None

def load_feishu_webhook():
    # Check environment variable
    webhook = os.environ.get("FEISHU_WEBHOOK")
    if webhook:
        return webhook
    # Check local config.json
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, "config.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
                webhook = config.get("FEISHU_WEBHOOK")
                if webhook:
                    return webhook
        except Exception:
            pass
    return None

def call_gemini_api(prompt, system_instruction, api_key):
    models = ["gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-pro"]
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        contents = {
            "contents": [{"parts": [{"text": prompt}]}],
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "generationConfig": {"responseMimeType": "application/json"}
        }
        req_data = json.dumps(contents).encode("utf-8")
        
        # Up to 3 retries per model with exponential backoff
        for attempt in range(3):
            try:
                req = urllib.request.Request(
                    url,
                    data=req_data,
                    headers={"Content-Type": "application/json"},
                    method="POST"
                )
                with urllib.request.urlopen(req, timeout=45) as res:
                    response_data = json.loads(res.read().decode("utf-8"))
                    candidates = response_data.get("candidates", [])
                    if candidates:
                        text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                        if text and text.strip():
                            return text
            except Exception as e:
                print(f"Gemini API ({model}, attempt {attempt+1}) failed: {e}", file=sys.stderr)
                time.sleep(2 ** attempt)
    return None

def extract_json_from_response(text):
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        nl_idx = cleaned.find("\n")
        if nl_idx != -1:
            cleaned = cleaned[nl_idx:].strip()
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3].strip()
    try:
        return json.loads(cleaned)
    except Exception as e:
        print(f"Failed to parse JSON from Gemini response: {e}\nRaw response: {text}", file=sys.stderr)
        return None

def send_via_webhook(webhook_url, title, content_markdown):
    headers = {"Content-Type": "application/json"}
    body = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": title},
                "template": "blue"
            },
            "elements": [
                {
                    "tag": "markdown",
                    "content": content_markdown
                }
            ]
        }
    }
    req_data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        webhook_url,
        data=req_data,
        headers=headers,
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            res_body = res.read().decode("utf-8")
            data = json.loads(res_body)
            if data.get("code") == 0:
                print("Successfully sent message via Webhook.")
                return True
            else:
                print(f"Webhook failed: {data}", file=sys.stderr)
                return False
    except Exception as e:
        print(f"Error sending Webhook: {e}", file=sys.stderr)
        return False

def send_via_lark_cli(chat_id, title, content_markdown):
    js_path = r"C:\Users\JasonJia\AppData\Roaming\npm\node_modules\@larksuite\cli\scripts\run.js"
    card_markdown = f"# 🪷 {title}\n\n{content_markdown}"
    try:
        result = subprocess.run([
            "node",
            js_path,
            "im",
            "+messages-send",
            "--chat-id",
            chat_id,
            "--markdown",
            card_markdown
        ], capture_output=True, text=True)
        if result.returncode == 0:
            print("Successfully sent message via Lark CLI.")
            return True
        else:
            print(f"Lark CLI failed: {result.stderr}", file=sys.stderr)
            return False
    except Exception as e:
        print(f"Error running Lark CLI: {e}", file=sys.stderr)
        return False

def parse_paragraph_item(paragraphs, idx):
    item = paragraphs[idx]
    if isinstance(item, dict):
        orig = item.get("original", "").strip()
        trans = item.get("translation", "").strip()
        notes_raw = item.get("notes", [])
        notes = notes_raw if isinstance(notes_raw, list) else ([notes_raw] if notes_raw else [])
        return orig, trans, notes
    else:
        return str(item).strip(), "", []

def extract_meaningful_paragraph(chapter, initial_idx, min_target_length=60):
    """
    Smart paragraph extraction for all classics (Jingang Jing, Daodejing, Lunyu, Yijing, etc.):
    If the initial paragraph is too short (< 60 chars) or a transitional sentence,
    automatically expands and merges adjacent paragraphs to form a meaningful, coherent text block.
    """
    paragraphs = chapter.get("paragraphs", [])
    if not paragraphs:
        return "", "", []
        
    start_idx = initial_idx
    end_idx = initial_idx
    
    orig_list = []
    trans_list = []
    notes_list = []
    
    o, t, n = parse_paragraph_item(paragraphs, initial_idx)
    orig_list.append(o)
    if t: trans_list.append(t)
    notes_list.extend(n)
    
    curr_len = len(o)
    
    def is_transitional_or_short(text):
        if len(text) < min_target_length:
            return True
        short_triggers = ["如是我聞：", "爾時，世尊而說偈言：", "「不也，世尊！」", "「唯然。世尊！願樂欲聞。」", "子曰：", "○"]
        for tr in short_triggers:
            if text == tr or (text.startswith(tr) and len(text) < 30):
                return True
        return False
        
    while end_idx + 1 < len(paragraphs) and (curr_len < min_target_length or is_transitional_or_short("\n".join(orig_list))):
        end_idx += 1
        o_next, t_next, n_next = parse_paragraph_item(paragraphs, end_idx)
        orig_list.append(o_next)
        if t_next: trans_list.append(t_next)
        notes_list.extend(n_next)
        curr_len += len(o_next)
        if curr_len >= 300:
            break
            
    while start_idx - 1 >= 0 and curr_len < min_target_length:
        start_idx -= 1
        o_prev, t_prev, n_prev = parse_paragraph_item(paragraphs, start_idx)
        orig_list.insert(0, o_prev)
        if t_prev: trans_list.insert(0, t_prev)
        notes_list = n_prev + notes_list
        curr_len += len(o_prev)
        if curr_len >= 300:
            break

    combined_orig = "\n".join(orig_list)
    combined_trans = "\n".join(trans_list) if trans_list else ""
    
    return combined_orig, combined_trans, notes_list

def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        
    script_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(script_dir, "data")
    
    gemini_key = load_gemini_api_key()
    
    # Attempt selection and generation up to 5 times for robustness
    final_title = ""
    final_chapter_title = ""
    final_original_text = ""
    final_translation = ""
    final_explanation = ""
    final_pre_notes = []
    
    selected_file = random.choice(CLASSICS_FILES)
    json_path = os.path.join(data_dir, selected_file)
    print(f"Selected classic file: {selected_file}")
    
    if not os.path.exists(json_path):
        print(f"Error: {json_path} does not exist.", file=sys.stderr)
        sys.exit(1)
        
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    title = data.get("title", "国学经典")
    chapters = data.get("chapters", [])
    if not chapters:
        print("Error: No chapters found.", file=sys.stderr)
        sys.exit(1)

    max_attempts = 5
    for attempt in range(max_attempts):
        chapter = random.choice(chapters)
        chapter_title = chapter.get("title", "正文")
        paragraphs = chapter.get("paragraphs", [])
        if not paragraphs:
            continue
            
        initial_idx = random.randrange(len(paragraphs))
        original_text, pre_translation, pre_notes = extract_meaningful_paragraph(chapter, initial_idx)
        
        if not original_text or len(original_text.strip()) < 5:
            continue
            
        print(f"[Attempt {attempt+1}/{max_attempts}] Picked: {title} - {chapter_title}")
        print(f"Original Text (length {len(original_text)}):\n{original_text[:60]}...")
        
        translation = pre_translation
        explanation = ""
        
        if gemini_key:
            print("Calling Gemini API for master-level translation and reflection...")
            masters = BOOK_MASTERS.get(selected_file, "钱穆、南怀瑾等诸子百家解读大师")
            system_instruction = (
                f"你是一位精通儒释道经典、融汇贯通传统文化的国学大师（在解读本书时，你的风格与见解深度融合了{masters}的学术与修身精髓）。\n"
                "针对给出的国学经典段落（及可能附带的现有译文和注释），请提供最符合权威学术释义的现代白话译文，"
                "并结合国学大师级别的深厚智慧，为现代读者撰写一段立意深远、直击人心、用于修身省己的人生启迪与生活修行指南。\n"
                "要求：内容必须深刻、有启发性，避免平庸空洞的鸡汤词句。请输出符合以下JSON Schema的JSON对象：\n"
                "{\n"
                '  "translation": "现代白话译文",\n'
                '  "explanation": "国学大师级的人生启迪与修身指南"\n'
                "}\n"
                "请直接输出该JSON对象，不要带任何 markdown 的包围代码块标识符（如 ```json）。"
            )
            
            prompt = f"书名：《{title}》\n章节：{chapter_title}\n原文：\n{original_text}\n"
            if pre_translation:
                prompt += f"参考白话译文：\n{pre_translation}\n"
            if pre_notes:
                prompt += "参考注释：\n" + "\n".join(pre_notes) + "\n"
                
            response_text = call_gemini_api(prompt, system_instruction, gemini_key)
            result_json = extract_json_from_response(response_text)
            
            if result_json:
                translation = result_json.get("translation", translation)
                explanation = result_json.get("explanation", "")
                
        # Validation: If API key is provided, we MUST have a valid explanation/translation
        if gemini_key and (not translation or not explanation):
            print(f"Attempt {attempt+1} failed to produce complete AI explanation/translation. Retrying with another paragraph...", file=sys.stderr)
            continue
            
        # Success!
        final_title = title
        final_chapter_title = chapter_title
        final_original_text = original_text
        final_translation = translation
        final_explanation = explanation
        final_pre_notes = pre_notes
        break

    # If all attempts failed when gemini_key is set, abort push rather than sending incomplete card
    if gemini_key and (not final_translation or not final_explanation):
        print("CRITICAL ERROR: Failed to generate master-level AI translation/explanation after multiple attempts. Aborting push to prevent sending incomplete content.", file=sys.stderr)
        sys.exit(1)
        
    # Formulate date and lunar calendar (UTC+8)
    date_str = ""
    try:
        from datetime import datetime, timezone, timedelta
        from zhdate import ZhDate
        tz_beijing = timezone(timedelta(hours=8))
        now_beijing = datetime.now(timezone.utc) + timedelta(hours=8)
        now_beijing_naive = now_beijing.replace(tzinfo=None)
        lunar_date = ZhDate.from_datetime(now_beijing_naive)
        lunar_str = lunar_date.chinese()
        parts = lunar_str.split()
        lunar_md = parts[0][5:] if len(parts[0]) > 5 else parts[0]
        date_str = f"📅 **{now_beijing.strftime('%Y年%m月%d日')}** (农历{lunar_md})\n\n"
    except Exception as e:
        print(f"Failed to get lunar date: {e}", file=sys.stderr)
        try:
            from datetime import datetime, timezone, timedelta
            now_beijing = datetime.now(timezone.utc) + timedelta(hours=8)
            date_str = f"📅 **{now_beijing.strftime('%Y年%m月%d日')}**\n\n"
        except Exception:
            pass

    # Formulate markdown text for Feishu
    markdown_content = date_str
    markdown_content += f"**【经典出处】**\n《{final_title}》 · {final_chapter_title}\n\n"
    markdown_content += f"**【经典原文】**\n> {final_original_text}\n\n"
    
    if final_translation:
        markdown_content += f"**【白话译文】**\n{final_translation}\n\n"
        
    if final_explanation:
        markdown_content += f"**【大师启迪】**\n{final_explanation}\n\n"
    else:
        # Fallback if no AI key
        if final_pre_notes:
            markdown_content += "**【字词注解】**\n" + "\n".join(f"- {note}" for note in final_pre_notes) + "\n\n"
        if not gemini_key:
            markdown_content += "*(提示：系统未检测到 GEMINI_API_KEY。配置密钥后，云端可自动生成大师级的译文和修身启迪。)*\n"
            
    # Send message
    webhook_url = load_feishu_webhook()
    card_title = "🪷 每日国学经典"
    
    success = False
    if webhook_url:
        print("Sending via Feishu Webhook...")
        success = send_via_webhook(webhook_url, card_title, markdown_content)
    else:
        print("No FEISHU_WEBHOOK configured. Falling back to local Lark CLI...")
        success = send_via_lark_cli(CHAT_ID, card_title, markdown_content)
        
    if success:
        print("Daily classics push completed successfully!")
    else:
        print("Failed to complete push.", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
