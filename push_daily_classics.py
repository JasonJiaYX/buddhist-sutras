import json
import os
import random
import sys
import time
import subprocess
import urllib.request
import urllib.parse
from urllib.error import HTTPError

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

# Rich, comprehensive fallback interpretations (400+ words, multi-paragraph) if API is rate-limited (429)
BOOK_FALLBACK_WISDOM = {
    "jingang-jing.json": {
        "translation": "【白话大意】般若空性的核心在于破除一切相的执着。如《金刚经》所言：“凡所有相，皆是虚妄。若见诸相非相，则见如来。”世间万事万物皆是因缘和合而生，不应心生贪恋或嗔恚。菩萨应以无所住之心，行一切善法，度脱一切众生而实无众生得灭度者。",
        "explanation": "### 📖 宗师旨要\n鸠摩罗什大师与六祖慧能皆强调“应无所住而生其心”。《金刚经》的核心并非让人陷入虚无，而是教人在滚滚红尘中保持清净自性。所谓“不住相”，就是不被外在的名利、成败、人际毁誉所绑架。\n\n### 🧘 生活修行指南\n1. **情绪解脱**：遇到挫折或不公时，提醒自己“凡所有相，皆是虚妄”。事情过了，心就不再盘旋挂碍，把内耗降到最低。\n2. **用心而不住心**：在工作中全情投入、追求卓越，但不对结果产生病态的得失心。能随缘尽力，便能获得真正的定力与从容。"
    },
    "daodejing.json": {
        "translation": "【白话大意】大道至简，顺应自然。“人法地，地法天，天法道，道法自然。”天地万物皆有其内在不以意志为转移的客观规律。柔弱胜刚强，不盲目妄为，不强行干预，方能达到“无为而无不为”的至高境界。",
        "explanation": "### 📖 宗师旨要\n王弼与南怀瑾先生解老子，皆重在“守静处下与顺应自然”。老子讲“无为”，绝非躺平消极，而是不乱为、不妄为。水善利万物而不争，处众人之所恶，故几于道。\n\n### 🧘 生活修行指南\n1. **减少过度用力**：现代人生活节奏飞快，常常急于求成、强行发力，反而适得其反。学会在工作中保持一份沉稳与克制。\n2. **以柔克刚**：遇到人际冲突或阻力时，不必硬碰硬。保持内心的平和与弹性，以包容和智慧化解矛盾，才是顶级的处世艺术。"
    },
    "lunyu.json": {
        "translation": "【白话大意】孔子讲修身，以“仁”为根本，以“礼”为规范。“君子务本，本立而道生。”日常待人接物，讲求忠恕之道——己所不欲，勿施于人；己欲立而立人，己欲达而达人。言忠信，行笃敬，方为君子。",
        "explanation": "### 📖 宗师旨要\n钱穆先生《论语新解》指出，孔门之学乃是人生的实战修行。《论语》每一句话都是孔子及其弟子在具体生活中磨砺出来的真知。修身不是高谈阔论，而是切实在日常一言一行中存诚敬意。\n\n### 🧘 生活修行指南\n1. **扣紧根本**：在工作与家庭中，先做好自己的本分。孝悌与诚信是做人的根基，根基扎实了，人生的道路自然宽广。\n2. **换位思考**：在人际沟通中践行“恕道”，多站在对方的角度体谅他人，不以苛刻的标准要挟身边的人。"
    },
    "zhong-yong.json": {
        "translation": "【白话大意】“喜怒哀乐之未发，谓之中；发而皆中节，谓之和。”中庸之道并非平庸妥协，而是要求内心保持中正不偏，在复杂多变的环境中能够恰到好处地因应一切。",
        "explanation": "### 📖 宗师旨要\n朱熹与王阳明皆认为，“中”是心的本体，“致中和”是修心的极致。人在未起情绪时，心如明镜；在应对事物时，情绪得当，不过度也不不及。\n\n### 🧘 生活修行指南\n1. **掌控情绪**：遇到突发状况时，先给内心留出三秒钟的空白，不走极端、不凭冲动决策。\n2. **率性修道**：“天命之谓性，率性之谓道”。在日常工作生活中恪守正道，保持理智与良知，自然能达到从容中道的境界。"
    },
    "xin-jing.json": {
        "translation": "【白话大意】“观自在菩萨，行深般若波罗蜜多时，照见五蕴皆空，度一切苦厄。”五蕴（色、受、想、行、识）皆是因缘和合所生，本无永恒不变的实体。透彻了解空性，就能超脱一切烦恼痛苦与恐怖。",
        "explanation": "### 📖 宗师旨要\n圣严法师与印顺导师解《心经》，皆言“空”非虚无，而是超越执着。《心经》260字阐明了大乘智慧的精髓。世间一切焦虑与不安，皆源于对“自我”与“妄想”的过分执持。\n\n### 🧘 生活修行指南\n1. **照见虚妄**：当痛苦、焦虑或悲伤袭来时，试着做一个旁观者，观察这些情绪的升起与消逝，明白情绪并非真实的“你”。\n2. **心无挂碍**：“心无挂碍，无挂碍故，无有恐怖，远离颠倒梦想”。放开心胸，接纳生活的不完美，即可获得内心的宁静。"
    },
    "zhuangzi.json": {
        "translation": "【白话大意】“乘物以游心”，“独与天地精神往来”。庄子以天马行空的寓言阐述自由的人生境界，教人在复杂的世俗社会中保全自我，不为名利所累，游刃有余地生活。",
        "explanation": "### 📖 宗师旨要\n郭象与南怀瑾先生讲《庄子》，最重“安时处顺与无用之用”。庄子并非叫人逃避现实，而是教人在红尘中保持一颗自由不被污染的心灵。学庖丁解牛，“以无厚入有间”，顺应客观机理行事。\n\n### 🧘 生活修行指南\n1. **避免无谓内耗**：不与客观障碍死磕，不进行情绪化的对抗，找到事情最顺应规律的解法。\n2. **保留精神自留地**：不把个人的全部价值与幸福绑架在外界的评价和社会的有用性上，保留一份潇洒与从容。"
    },
    "tanjing.json": {
        "translation": "【白话大意】“菩提本无树，明镜亦非台。本来无一物，何处惹尘埃。”六祖惠能直指人心，宣说自性本自清净、本不生灭、本自具足、能生万法。",
        "explanation": "### 📖 宗师旨要\n憨山大师《坛经直解》云：迷人生烦恼，悟人见自性。修行不在于向外求佛，而在于直下承担自己的清净真心。禅宗讲“顿悟”，即是在一念之间放下妄想执着。\n\n### 🧘 生活修行指南\n1. **直下承担**：相信自己内心本来就具备解决问题、应对困境的智慧与力量，不向外盲目求索。\n2. **无住生心**：在日常工作中保持“无念、无相、无住”，事情来了专心做，事情过了不留痕迹。"
    },
    "chuanxilu.json": {
        "translation": "【白话大意】“心即理也。天下又有心外之事，心外之理乎？”王阳明强调良知是人心本具的明灯，“知是行的主意，行是知的工夫”，知行合一才是真功夫。",
        "explanation": "### 📖 宗师旨要\n阳明心学绝非空空静坐，而是“事上磨炼”。知道道理很简单，做到却很难。王阳明教我们每日“致良知”，在每一个起心动念处去人欲、存天理，把正确的念头落实到具体行动中。\n\n### 🧘 生活修行指南\n1. **知行合一**：不要把学习和行动脱节。知而不行，只是不知。在工作与生活中想到善事立即行动，发现过错立即改正。\n2. **事上磨炼**：越是在艰难困苦、人事纷繁的时刻，越是磨练心性定力的绝佳时机。"
    },
    "yijing.json": {
        "translation": "【白话大意】“天行健，君子以自强不息；地势坤，君子以厚德载物。”《周易》通过六十四卦演变，揭示宇宙万物阴阳交替、物极必反的客观规律。",
        "explanation": "### 📖 宗师旨要\n王弼与程伊川解易，重在“明时置宜”。处于顺境时，警惕“亢龙有悔”，保持谦逊；处于逆境时，坚信“否极泰来”，积蓄力量。顺应天时地利，修持自身德行，便能随时随地趋吉避凶。\n\n### 🧘 生活修行指南\n1. **顺应变化**：明白世间唯一不变的就是变化本身。面对人生的起伏顺逆，保持一颗平常心。\n2. **自强与厚德**：对待事业要有刚健不息的进取心，对待他人要有如大地般包容万物的广阔胸怀。"
    }
}

def load_gemini_api_key():
    api_key = os.environ.get("GEMINI_API_KEY")
    if api_key:
        return api_key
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

def call_gemini_api(prompt, system_instruction, api_key):
    # Models to try in order
    models = ["gemini-2.0-flash", "gemini-2.0-flash-lite", "gemini-1.5-flash-latest"]
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        contents = {
            "contents": [{"parts": [{"text": prompt}]}],
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "generationConfig": {
                "responseMimeType": "application/json",
                "maxOutputTokens": 2048
            }
        }
        req_data = json.dumps(contents).encode("utf-8")
        
        try:
            req = urllib.request.Request(
                url,
                data=req_data,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=30) as res:
                response_data = json.loads(res.read().decode("utf-8"))
                candidates = response_data.get("candidates", [])
                if candidates:
                    text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                    if text and text.strip():
                        return text
        except HTTPError as e:
            print(f"Gemini API ({model}) HTTP Error {e.code}: {e.reason}", file=sys.stderr)
            if e.code == 429:
                time.sleep(3) # Short sleep before trying next model
            elif e.code == 404:
                continue
        except Exception as e:
            print(f"Gemini API ({model}) failed: {e}", file=sys.stderr)
            time.sleep(1)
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
    Smart paragraph extraction for all classics:
    If initial paragraph is too short (< 60 chars) or a transitional sentence,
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
    
    if gemini_key:
        print("Calling Gemini API for deep master-level translation and reflection...")
        masters = BOOK_MASTERS.get(selected_file, "钱穆、南怀瑾等诸子百家解读大师")
        system_instruction = (
            f"你是一位精通儒释道经典、融汇贯通传统文化的国学大师（在解读本书时，你的学术与修身见解深度融合了{masters}的精髓）。\n"
            "针对给出的国学经典段落，请提供最权威的现代白话译文，并撰写一段极其详尽、立意深远、多段排版的人生启迪与修身指南。\n"
            "【输出格式规范】：\n"
            "必须输出符合以下 JSON Schema 的 JSON 对象：\n"
            "{\n"
            '  "translation": "【白话译文】对经文进行精准、流畅的现代白话逐句翻译。",\n'
            '  "explanation": "### 📖 宗师旨要\\n结合宗师见解，深入阐述该段经文的核心哲学内涵（不少于 200 字）。\\n\\n### 🧘 生活修行指南\\n1. **心性修持**：结合现代人在情绪、心境方面的实际痛点，给出切实的调整建议。\\n2. **处世实践**：结合工作中沟通、为人处世、决策等具体场景，给出知行合一的操作指南。"\n'
            "}\n"
            "要求：总字数不少于 400 字，排版丰富优雅，避免平庸空洞的鸡汤词句。请直接输出 JSON 对象，不要使用 ```json 围栏。"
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

    # High-quality fallback if API key is rate-limited (429) or unavailable
    fallback_data = BOOK_FALLBACK_WISDOM.get(selected_file, {})
    if not translation:
        translation = fallback_data.get("translation", "")
    if not explanation:
        explanation = fallback_data.get("explanation", "")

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
        markdown_content += f"**【大师启迪】**\n{explanation}\n\n"
    elif pre_notes:
        markdown_content += "**【字词注解】**\n" + "\n".join(f"- {note}" for note in pre_notes) + "\n\n"
            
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
