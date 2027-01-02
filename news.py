#!/usr/bin/env python3
"""全球大事：抓公开 RSS，分类后生成 news.json。

源（全中文，2027-01-02 本地验证可通、可解析、日期新鲜）：
- BBC中文 / 德国之声中文 / 中新网即时+国际+财经 / 虎嗅 / 钛媒体 / 经济观察网 / 联合国新闻中文
- 英文源 BBC国际 已去掉。人民网、FT中文网 RSS 为旧闻（2025/2026-11）不加；
  新华网/央视/环球网/澎湃/财联社等无可用公开 RSS（404或不可解析）不加。
失败保留旧 news.json，不覆盖为空。
"""
import html
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "news.json")
BJ = timezone(timedelta(hours=8))
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}

SOURCES = [
    ("BBC中文", "https://feeds.bbci.co.uk/zhongwen/simp/rss.xml"),
    ("德国之声", "https://rss.dw.com/rdf/rss-chi-all"),
    ("中新网", "https://www.chinanews.com.cn/rss/scroll-news.xml"),
    ("中新网国际", "https://www.chinanews.com.cn/rss/world.xml"),
    ("中新网财经", "https://www.chinanews.com.cn/rss/finance.xml"),
    ("虎嗅", "https://www.huxiu.com/rss/0.xml"),
    ("钛媒体", "https://www.tmtpost.com/rss.xml"),
    ("经济观察网", "https://www.eeo.com.cn/rss.xml"),
    ("联合国新闻", "https://news.un.org/feed/subscribe/zh/news/all/rss.xml"),
]
PER_SOURCE_CAP = 12   # 每源最多取12条，避免高频源刷满
MAX_ITEMS = 60

# ---------------- 分类关键词（中英） ----------------
CATEGORY_KEYWORDS = {
    "灾害天气": [
        "地震", "海啸", "台风", "飓风", "洪水", "洪灾", "暴雨", "暴雪", "雪崩",
        "山火", "野火", "火灾", "火山", "干旱", "热浪", "寒潮", "泥石流", "滑坡",
        "塌方", "风暴", "龙卷风", "冰雹", "疫情", "病毒", "感染", "病例", "瘟疫",
        "earthquake", "tsunami", "hurricane", "typhoon", "flood", "wildfire",
        "volcano", "storm", "avalanche", "landslide", "drought", "heatwave",
        "blizzard", "tornado", "outbreak", "epidemic", "snow", "weather",
    ],
    "政治军事": [
        "战争", "军事", "军队", "导弹", "空袭", "袭击", "轰炸", "停火", "和平协议",
        "总统", "首相", "总理", "国会", "议会", "选举", "大选", "投票", "政变",
        "制裁", "外交", "外长", "大使", "联合国", "北约", "核武器", "核武", "武器",
        "士兵", "部队", "边境", "领土", "主权", "台海", "两岸", "统一", "独立",
        "抗议", "示威", "镇压", "人权", "难民", "移民政策", "关税战", "贸易战",
        "习近平", "特朗普", "普京", "拜登", "政府", "内阁", "法案", "签署法案",
        "war", "military", "missile", "airstrike", "attack", "ceasefire", "president",
        "election", "parliament", "sanction", "nato", "nuclear", "troops", "border",
        "protest", "refugee", "trump", "putin", "government", "minister", "summit",
        "invasion", "cease-fire", "hostage", "gaza", "ukraine", "taiwan",
    ],
    "经济金融": [
        "经济", "股市", "股票", "股价", "指数", "通胀", "通货膨胀", "利率", "降息",
        "加息", "央行", "银行", "金融", "贸易", "关税", "出口", "进口", "GDP",
        "增长", "衰退", "失业", "就业", "房价", "房地产", "楼市", "破产", "债务",
        "油价", "石油", "天然气", "黄金", "比特币", "加密货币", "汇率", "人民币",
        "美元", "欧元", "市场", "投资", "企业", "公司", "营收", "利润", "亏损",
        "消费", "物价", "能源价格", "账单", "贷款", "抵押", "汽车产业", "芯片产业",
        "economy", "economic", "stock", "market", "inflation", "interest rate",
        "bank", "trade", "tariff", "export", "growth", "recession", "unemployment",
        "oil price", "energy bill", "mortgage", "debt", "bankrupt", "investor",
        "shares", "dollar", "business", "company", "price cap",
    ],
    "科技": [
        "科技", "人工智能", "AI", "芯片", "半导体", "机器人", "航天", "火箭",
        "卫星", "太空", "月球", "火星", "互联网", "软件", "手机", "电动车",
        "新能源汽车", "自动驾驶", "量子", "黑客", "网络安全", "数据泄露",
        "社交媒体", "平台", "算法", "科学家", "研究发现", "创新", "专利",
        "technology", "artificial intelligence", "chip", "semiconductor", "robot",
        "space", "rocket", "satellite", "moon", "mars", "internet", "software",
        "electric vehicle", "quantum", "hacker", "cyber", "scientists", "research",
        "meta ai", "google", "apple", "microsoft", "nvidia", "openai",
    ],
    "社会": [
        "社会", "文化", "教育", "学校", "大学", "学生", "医院", "医疗", "健康",
        "禁烟", "婚姻", "结婚", "生育", "人口", "老龄", "退休", "养老金",
        "犯罪", "警方", "警察", "法院", "判刑", "起诉", "审判", "事故", "车祸",
        "坠机", "沉船", "失踪", "救援", "游客", "旅游", "节日", "庆祝", "新年",
        "电影", "音乐", "体育", "比赛", "奥运", "足球", "冠军", "演员", "歌手",
        "city", "school", "hospital", "health", "police", "court", "trial",
        "accident", "crash", "missing", "rescue", "tourist", "festival",
        "celebrat", "film", "music", "sport", "olympic", "actor", "singer",
        "smoking ban", "marriage", "population",
    ],
}
# 分类平局时的优先顺序
CATEGORY_ORDER = ["灾害天气", "政治军事", "经济金融", "科技", "社会"]

BREAKING_KEYWORDS = [
    "地震", "海啸", "空袭", "轰炸", "袭击", "爆炸", "雪崩", "坠机", "枪击",
    "earthquake", "tsunami", "airstrike", "bombing", "explosion", "shooting",
    "avalanche", "plane crash",
]
MAJOR_KEYWORDS = [
    "战争", "死亡", "遇难", "丧生", "停火", "政变", "制裁", "破产", "衰退",
    "核武器", "入侵", "占领", "大选结果", "总统宣布", "签署法案", "禁止",
    "war", "killed", "kill ", "dead", "deadly", "deaths", "dies", "ceasefire", "coup", "sanction",
    "bankrupt", "recession", "invasion", "banned", "ban on",
]
IMPORTANT_KEYWORDS = [
    "总统", "首相", "总理", "政府", "国会", "联合国", "央行", "利率", "关税",
    "选举", "外交", "疫情", "病毒", "台风", "洪水", "火灾", "事故", "失踪",
    "president", "government", "parliament", "election", "tariff", "flood",
    "fire", "accident", "missing", "minister", "summit", "agreement",
]


def clean_text(s):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def truncate(s, n=120):
    return s if len(s) <= n else s[:n].rstrip() + "…"


def localname(tag):
    return tag.rsplit("}", 1)[-1]


def parse_date(s):
    if not s:
        return None
    s = s.strip()
    try:
        dt = parsedate_to_datetime(s)
        if dt is not None:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def fetch_source(name, url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
    root = ET.fromstring(raw)
    items = []
    for el in root.iter():
        if localname(el.tag) != "item":
            continue
        fields = {}
        for child in el:
            key = localname(child.tag)
            if key not in fields and child.text:
                fields[key] = child.text.strip()
        title = clean_text(fields.get("title", ""))
        link = (fields.get("link") or "").strip()
        if not title or not link:
            continue
        dt = parse_date(fields.get("pubDate") or fields.get("date") or "")
        summary = truncate(clean_text(fields.get("description", "")), 120)
        subject = clean_text(fields.get("subject", ""))
        items.append({
            "title": title,
            "summary": summary,
            "source": name,
            "url": link,
            "_dt": dt,
            "_subject": subject,
        })
    return items


def classify(title, summary, subject=""):
    text_title = title.lower()
    text_all = (title + " " + summary + " " + subject).lower()
    scores = {}
    for cat, kws in CATEGORY_KEYWORDS.items():
        score = 0
        for kw in kws:
            k = kw.lower()
            if k in text_title:
                score += 3
            elif k in text_all:
                score += 1
        scores[cat] = score
    best = max(CATEGORY_ORDER, key=lambda c: (scores[c], -CATEGORY_ORDER.index(c)))
    return best if scores[best] > 0 else "社会"


def importance(title, summary):
    text = (title + " " + summary).lower()
    title_l = title.lower()
    if any(k.lower() in text for k in BREAKING_KEYWORDS):
        return "突发"
    if any(k.lower() in text for k in MAJOR_KEYWORDS):
        return "重大"
    if any(k.lower() in title_l for k in IMPORTANT_KEYWORDS):
        return "重要"
    return "一般"


def norm_key(item):
    t = re.sub(r"[\s\W_]+", "", item["title"].lower())
    return t or item["url"]


def main():
    all_items = []
    stats = {}
    for name, url in SOURCES:
        try:
            got = fetch_source(name, url)
            got.sort(key=lambda x: x["_dt"] or datetime.min.replace(tzinfo=timezone.utc),
                     reverse=True)
            kept = got[:PER_SOURCE_CAP]
            stats[name] = f"ok {len(got)}条, 取{len(kept)}"
            all_items.extend(kept)
        except Exception as e:
            stats[name] = f"FAIL {type(e).__name__}: {e}"
            print(f"[warn] {name} 抓取失败: {e}", file=sys.stderr)

    for name, s in stats.items():
        print(f"{name}: {s}")

    if not all_items:
        print("[error] 全部源失败，保留旧 news.json 不覆盖", file=sys.stderr)
        return 1

    # 去重（标题归一化 / 链接）
    seen_titles, seen_urls, deduped = set(), set(), []
    for it in all_items:
        k = norm_key(it)
        if k in seen_titles or it["url"] in seen_urls:
            continue
        seen_titles.add(k)
        seen_urls.add(it["url"])
        deduped.append(it)

    deduped.sort(key=lambda x: x["_dt"] or datetime.min.replace(tzinfo=timezone.utc),
                 reverse=True)
    deduped = deduped[:MAX_ITEMS]

    items = []
    for it in deduped:
        dt = it["_dt"]
        published = dt.astimezone(BJ).strftime("%Y-%m-%d %H:%M") if dt else ""
        items.append({
            "title": it["title"],
            "summary": it["summary"],
            "source": it["source"],
            "url": it["url"],
            "published": published,
            "category": classify(it["title"], it["summary"], it.get("_subject", "")),
            "importance": importance(it["title"], it["summary"]),
        })

    if not items:
        print("[error] 无有效条目，保留旧 news.json 不覆盖", file=sys.stderr)
        return 1

    data = {
        "updated_at": datetime.now(BJ).strftime("%Y-%m-%d %H:%M:%S 北京时间"),
        "note": "全球大事：公开RSS聚合（全中文：BBC中文/德国之声/中新网/虎嗅/钛媒体/经济观察网/联合国新闻），每2小时自动更新，点击标题看原文。",
        "items": items,
    }
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, OUT)

    from collections import Counter
    print(f"生成 {OUT}: {len(items)}条")
    print("分类:", dict(Counter(i['category'] for i in items)))
    print("重要性:", dict(Counter(i['importance'] for i in items)))
    print("来源:", dict(Counter(i['source'] for i in items)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
