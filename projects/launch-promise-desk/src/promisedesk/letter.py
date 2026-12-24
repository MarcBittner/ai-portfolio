"""The reply to the customer. Code owns every date in it, whoever writes the words."""
import re
from datetime import date

from . import gateway, text

SYSTEM = """You write a short, plain reply from a regional technical lead to a customer about the go-live date of their AI agent.
Use only the facts given and write every date exactly as given. Never mention other customers, money, durations or guarantees.
Ask the customer to answer. No subject line, no placeholders, no signature. Under 130 words."""
GUARANTEE = re.compile(r"guarant|гарант", re.IGNORECASE)
OTHERS = re.compile(r"(another|other) (customer|client)|escalation|incident|друг\w+ (клиент|заказчик)|инцидент|эскалац", re.IGNORECASE)
DURATION = re.compile(r"\b(\d+|one|two|three|four|five|six|two or three|дв\w+|три|четыре|пять)[\s-]+(working |рабочи\w+ )?(day|week|month|дн|недел|месяц)", re.IGNORECASE)


def later_name(x: dict, language: str) -> str:
    return x.get("nameRu") or x["name"] if language == "ru" else x["name"]


def problem(draft: str, f: dict) -> str:
    lang = f["language"]
    low = draft.casefold()
    letters = re.findall(r"[^\W\d_]", draft)
    cyrillic = sum("а" <= c.lower() <= "я" or c in "ёЁ" for c in letters) / max(1, len(letters))
    if (cyrillic > 0.6) != (lang == "ru"):
        return "The draft was in the wrong language"
    if f["date"] and text.show(f["date"], lang).casefold() not in low:
        return "The draft left out the date"
    for x in f["later"]:
        if later_name(x, lang).casefold() not in low:
            return f"The draft left out {x['name']}"
        if x["date"] and text.show(x["date"], lang).casefold() not in low:
            return f"The draft left out the date for {x['name']}"
    allowed = {f["asked"], f["date"], *(x["date"] for x in f["later"])}
    if any(d.isoformat() not in allowed for d in text.dates(draft, date.fromisoformat(f["asked"]))) or DURATION.search(draft):
        return "The draft invented a date or a duration"
    if GUARANTEE.search(draft):
        return "The draft gave a guarantee"
    if OTHERS.search(draft) or any(len(o) > 2 and o.casefold() in low for o in f["others"]):
        return "The draft mentioned another customer"
    if sum(map(len, text.money(draft))):
        return "The draft mentioned money"
    return ""


def template(f: dict) -> str:
    lang, ru = f["language"], f["language"] == "ru"
    asked = text.show(f["asked"], lang)
    when = text.show(f["date"], lang) if f["date"] else ""
    needs = [later_name(n, lang) for n in f["needs"]]
    lines = [f"Здравствуйте, команда {f['customer']}!" if ru else f"Dear {f['customer']} team,"]
    if f["verdict"] == "blocked":
        lines.append(f"Вы просили запуск к {asked}. Сейчас мы не можем назвать дату запуска: одной из нужных частей ещё нет." if ru
                     else f"You asked to go live on {asked}. We cannot give you a launch date today, because one part you need does not exist yet.")
    elif f["date"] == f["asked"]:
        lines.append(f"Подтверждаем дату запуска: {when}." if ru else f"We confirm your go-live date: {when}.")
    else:
        lines.append(f"Вы просили запуск к {asked}. Дата, за которую мы готовы отвечать: {when}." if ru
                     else f"You asked to go live on {asked}. The date we can stand behind is {when}.")
    if needs:
        head = ("Что должно быть готово до запуска:" if ru else "What has to be in place before launch:") if f["verdict"] == "blocked" else (
            "Что мы завершим до запуска:" if ru else "What we will finish before launch:")
        lines.append(head + "".join(f"\n- {n}" for n in needs))
    for x in f["later"]:
        name = later_name(x, lang)
        if x["date"]:
            lines.append(f"Вторым выпуском, к {text.show(x['date'], lang)}: {name}." if ru
                         else f"In a second release, by {text.show(x['date'], lang)}: {name}.")
        else:
            lines.append(f"Для этой части даты пока нет: {name}." if ru else f"We have no date yet for this part: {name}.")
    if f["verdict"] == "blocked":
        lines.append("Готовы обсудить, что можно запустить без этой части. Подходит ли вам такой разговор?" if ru
                     else "We would like to talk about what could go live without it. Would that help?")
    else:
        lines.append("Пожалуйста, ответьте, подходит ли вам такой план." if ru else "Please tell us whether this plan works for you.")
    return "\n\n".join(lines)


def facts(f: dict) -> str:
    lang = f["language"]
    out = [f"Write in {'Russian' if lang == 'ru' else 'English'}.", f"Customer: {f['customer']}", f"They asked for: {text.show(f['asked'], lang)}"]
    out.append(f"Date we can stand behind: {text.show(f['date'], lang)}" if f["date"] else "We cannot give any launch date today.")
    if f["needs"]:
        out.append("Must be in place first: " + "; ".join(later_name(n, lang) for n in f["needs"]))
    for x in f["later"]:
        out.append(f"Second release: {later_name(x, lang)}, " + (f"by {text.show(x['date'], lang)}" if x["date"] else "no date yet"))
    return "\n".join(out)


def write(f: dict, chat=gateway.chat) -> dict:
    try:
        draft, label = gateway.ask(chat, SYSTEM, facts(f))
        why = problem(draft, f)
        if why:
            raise gateway.Unavailable(why)
        return {"text": draft, "source": "model", "label": label,
                "note": "Code checked the dates, the language, and that no other customer, sum or guarantee is mentioned"}
    except gateway.Unavailable as e:
        return {"text": template(f), "source": "rules", "label": "standard letter", "note": str(e)}
