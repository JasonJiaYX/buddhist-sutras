import argparse
import json
import os
import random
import sys
import time
import urllib.request
from urllib.error import HTTPError

MODEL_CANDIDATES = [
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
]
REQUEST_TIMEOUT_SECONDS = 120
MIN_TRANSLATION_LENGTH = 10
MIN_EXPLANATION_LENGTH = 400
MAX_EXPLANATION_LENGTH = 1500
REQUIRED_EXPLANATION_HEADINGS = (
    "【原文要义】",
    "【人生启迪】",
    "【今日一事】",
    "【自省一问】",
)

# Available classics JSON files in data/
CLASSICS_FILES = [
    "daodejing.json", "taishang.json", "qingjingjing.json", 
    "lunyu.json", "zhong-yong.json", "liaofan.json", 
    "yinzhiwen.json", "xin-jing.json", "jingang-jing.json", 
    "pumen-pin.json", "zhong-lun.json", "yijing.json", "zhuangzi.json", "tanjing.json",
    "chuanxilu.json"
]

# Traditional commentary perspectives used as interpretive context, not quotations.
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
    "zhong-lun.json": "龙树菩萨、梵志青目、鸠摩罗什、吉藏大师（中观论疏）、印顺导师（中观论颂讲记）等中观缘起性空与八不中道宗师",
    "yijing.json": "王弼、程颐（伊川易传）、朱熹（周易本义）、南怀瑾（易经杂说）等易经象数与义理宗师",
    "zhuangzi.json": "郭象（庄子注）、成玄英（庄子疏）、陈鼓应（庄子今注今译）、南怀瑾（庄子諵譁）等庄子逍遥义理与玄学宗师",
    "tanjing.json": "六祖惠能、憨山大师（坛经直解）、南怀瑾（如何修证佛法）、圣严法师等禅宗心地法门与直指见性宗师",
    "chuanxilu.json": "王阳明（传习录、大学问）、钱德洪、徐爱、南怀瑾等阳明心学与知行合一宗师"
}

def load_gemini_api_keys():
    api_key_str = os.environ.get("GEMINI_API_KEY")
    if api_key_str:
        keys = [k.strip() for k in api_key_str.split(",") if k.strip()]
        if keys:
            return keys
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, "config.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
                api_key = config.get("GEMINI_API_KEY")
                if api_key:
                    return [api_key]
        except Exception:
            pass
    pusher_config = os.path.join(os.path.dirname(script_dir), "ai_news_pusher", "config.json")
    if os.path.exists(pusher_config):
        try:
            with open(pusher_config, "r", encoding="utf-8") as f:
                config = json.load(f)
                api_key = config.get("GEMINI_API_KEY")
                if api_key:
                    return [api_key]
        except Exception:
            pass
    return []

def load_feishu_webhook():
    webhook = os.environ.get("FEISHU_WEBHOOK")
    if webhook:
        return webhook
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

def call_gemini_api(prompt, system_instruction, api_keys):
    if not api_keys:
        return None
    
    # Shuffle keys to load balance
    shuffled_keys = list(api_keys)
    random.shuffle(shuffled_keys)
    
    for key_index, api_key in enumerate(shuffled_keys, start=1):
        key_label = f"key {key_index}/{len(shuffled_keys)}"
        for model in MODEL_CANDIDATES:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            contents = {
                "contents": [{"parts": [{"text": prompt}]}],
                "systemInstruction": {"parts": [{"text": system_instruction}]},
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseSchema": {
                        "type": "OBJECT",
                        "properties": {
                            "translation": {"type": "STRING"},
                            "explanation": {"type": "STRING"}
                        },
                        "required": ["translation", "explanation"]
                    },
                    "maxOutputTokens": 8192
                }
            }
            req_data = json.dumps(contents).encode("utf-8")
            
            for attempt in range(2):
                try:
                    req = urllib.request.Request(
                        url,
                        data=req_data,
                        headers={
                            "Content-Type": "application/json",
                            "x-goog-api-key": api_key
                        },
                        method="POST"
                    )
                    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as res:
                        response_data = json.loads(res.read().decode("utf-8"))
                        candidates = response_data.get("candidates", [])
                        if candidates:
                            text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                            if text and text.strip():
                                parsed = extract_json_from_response(text)
                                validated, reason = _validate_generated_content_with_reason(parsed)
                                if validated:
                                    print(f"Successfully generated validated reflection using model {model} ({key_label})")
                                    return validated
                                print(
                                    f"Gemini response from {model} failed local quality validation ({reason}); trying fallback.",
                                    file=sys.stderr
                                )
                except HTTPError as e:
                    print(f"Gemini API ({key_label}, {model}, attempt {attempt+1}) HTTP Error {e.code}: {e.reason}", file=sys.stderr)
                    if e.code == 429:
                        time.sleep(3)
                        break  # Try next model or next key on 429
                    elif e.code in (400, 404):
                        break
                    elif attempt == 0:
                        time.sleep(3)
                except Exception as e:
                    print(f"Gemini API ({key_label}, {model}, attempt {attempt+1}) failed: {e}", file=sys.stderr)
                    if attempt == 0:
                        time.sleep(3)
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

def _validate_generated_content_with_reason(result):
    if not isinstance(result, dict):
        return None, "response is not a JSON object"

    translation = result.get("translation")
    explanation = result.get("explanation")
    if not isinstance(translation, str) or not isinstance(explanation, str):
        return None, "translation or explanation is not a string"

    translation = translation.strip()
    explanation = explanation.strip()
    if len(translation) < MIN_TRANSLATION_LENGTH:
        return None, f"translation too short ({len(translation)} < {MIN_TRANSLATION_LENGTH})"
    if not MIN_EXPLANATION_LENGTH <= len(explanation) <= MAX_EXPLANATION_LENGTH:
        return (
            None,
            f"explanation length {len(explanation)} outside [{MIN_EXPLANATION_LENGTH}, {MAX_EXPLANATION_LENGTH}]",
        )
    heading_positions = [explanation.find(heading) for heading in REQUIRED_EXPLANATION_HEADINGS]
    missing_headings = [
        heading for heading, position in zip(REQUIRED_EXPLANATION_HEADINGS, heading_positions) if position < 0
    ]
    if missing_headings:
        return None, f"missing required headings: {', '.join(missing_headings)}"
    if heading_positions != sorted(heading_positions):
        return None, "required headings are out of order"

    return {
        "translation": translation,
        "explanation": explanation
    }, None

def validate_generated_content(result):
    validated, _ = _validate_generated_content_with_reason(result)
    return validated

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

def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Generate and push a daily Chinese classic card.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate and print the card without sending it to Feishu."
    )
    return parser.parse_args(argv)

def main(argv=None):
    args = parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        
    script_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(script_dir, "data")
    
    gemini_keys = load_gemini_api_keys()
    if not gemini_keys and not args.dry_run:
        print("GEMINI_API_KEY is required for a real push. Use --dry-run for an offline plumbing check.", file=sys.stderr)
        sys.exit(1)
    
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

    chapter = random.choice(chapters)
    chapter_title = chapter.get("title", "正文")
    paragraphs = chapter.get("paragraphs", [])
    if not paragraphs:
        print("Error: No paragraphs in chapter.", file=sys.stderr)
        sys.exit(1)
        
    initial_idx = random.randrange(len(paragraphs))
    original_text, pre_translation, pre_notes = extract_meaningful_paragraph(chapter, initial_idx)
    
    print(f"Picked: {title} - {chapter_title}")
    print(f"Original Text (length {len(original_text)}):\n{original_text[:60]}...")
    
    translation = pre_translation
    explanation = ""
    
    if gemini_keys:
        print(f"Calling Gemini API across {len(gemini_keys)} keys for deep master-level translation and reflection...")
        masters = BOOK_MASTERS.get(selected_file, "钱穆、南怀瑾等诸子百家解读大师")
        system_instruction = (
            f"你是一位严谨、克制而有洞察力的中国经典人生解读者。解读本书时可参考{masters}所代表的传统注疏路径，但不得伪造引文、原话或具体归因。\n"
            "你的目标不是复述常识、堆砌名言或提供廉价安慰，而是帮助读者借一小段经典，看清一个真实的人生问题及其内在机制。\n"
            "【写作要求】：\n"
            "1. 白话译文必须准确、完整、流畅；不确定的字义或解释要使用审慎表述。\n"
            "2. 先从原文中找出一个最核心的矛盾或洞见，并说明它如何由原文推出，不得脱离文本生成通用鸡汤。\n"
            "3. 人生启迪必须形成清晰链条：原文判断 → 人性或处境的机制 → 当代生活中的表现 → 可执行的选择。\n"
            "4. 可从欲望与恐惧、得失与执着、关系与边界、选择与责任、痛苦与局限、自我认知与内在秩序中选择最贴合原文的主题；不要强行套入职场。\n"
            "5. explanation 内使用以下四个小标题自然展开：【原文要义】【人生启迪】【今日一事】【自省一问】。\n"
            "6. 【今日一事】只给一个当天可以完成的具体行动；【自省一问】只提出一个值得诚实回答的问题。\n"
            "7. 明确区分经文字面含义、传统解释路径与现代延伸；有争议处不得包装成定论。\n"
            "8. 不得声称生成内容是某位古今学者或宗教人物的原话，不得编造典籍出处。\n"
            "9. 语言应清醒、平实、有穿透力，不说教，不故作玄奥，不夸大，不使用空泛的励志套话。\n"
            "10. explanation 总长度为 600~1000 个汉字，多段落自然排版，避免重复。\n"
            "【输出格式规范】：\n"
            "必须输出符合以下 JSON Schema 的 JSON 对象：\n"
            "{\n"
            '  "translation": "现代白话译文（对经文进行精准、流畅的现代白话逐句翻译）",\n'
            '  "explanation": "有文本依据的人生启迪，依次包含【原文要义】【人生启迪】【今日一事】【自省一问】（600-1000字）"\n'
            "}\n"
            "请直接输出 JSON 对象，不要带任何 markdown 包围代码块标识符（如 ```json）。"
        )
        
        prompt = f"书名：《{title}》\n章节：{chapter_title}\n原文：\n{original_text}\n"
        if pre_translation:
            prompt += f"参考白话译文：\n{pre_translation}\n"
        if pre_notes:
            prompt += "参考注释：\n" + "\n".join(pre_notes) + "\n"
            
        result_json = call_gemini_api(prompt, system_instruction, gemini_keys)
        
        if result_json:
            translation = result_json.get("translation", translation)
            explanation = result_json.get("explanation", "")

    # STRICT QUALITY GUARD:
    # If API keys are provided, but AI failed to generate real deep reflection (e.g. 429 rate limit across all keys),
    # DO NOT send any repetitive template text! Abort push to guarantee 100% genuine content quality.
    if gemini_keys and (not translation or not explanation):
        print("AI generation failed model fallback or local quality validation. Aborting push.", file=sys.stderr)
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
    markdown_content += f"**【经典出处】**\n《{title}》 · {chapter_title}\n\n"
    markdown_content += f"**【经典原文】**\n> {original_text}\n\n"
    
    if translation:
        markdown_content += f"**【白话译文】**\n{translation}\n\n"
        
    if explanation:
        markdown_content += f"**【人生启迪｜AI 辅助解读】**\n{explanation}\n\n"
    elif pre_notes:
        markdown_content += "**【字词注解】**\n" + "\n".join(f"- {note}" for note in pre_notes) + "\n\n"
            
    card_title = "🪷 每日国学经典"

    if args.dry_run:
        print("\n===== DRY RUN: NO MESSAGE SENT =====")
        print(f"# {card_title}\n")
        print(markdown_content)
        return

    webhook_url = load_feishu_webhook()
    if not webhook_url:
        print("FEISHU_WEBHOOK is required for a real push.", file=sys.stderr)
        sys.exit(1)

    print("Sending via Feishu Webhook...")
    success = send_via_webhook(webhook_url, card_title, markdown_content)
        
    if success:
        print("Daily classics push completed successfully!")
    else:
        print("Failed to complete push.", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
