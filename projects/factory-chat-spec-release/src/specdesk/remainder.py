"""What is left of a message once every word the rules understand is taken out.

A list of phrases that spoil a yes can never be complete. So a message that opens the gate is read the other way
round: it counts only if nothing is left over.
"""
import re

from .reader import normal

_ZH = (
    r"(?<=#)不锈钢|没有?问题|看不出区别|[金银铜]价涨了|不变|不改|不好意思|请?放心|确认|答应|同意|接受|批准|通过|认可|可以|没错|好的|好|行|能|会|已经?|收到|明白|知道了?|了解|谢谢|感谢|您好|你好|"
    r"我们|我厂|你们|您|客户|客人|这款|这批|这个|该款|此款|大货|生产|开始|安排|在排|排产|下单|等货|保证|一定|肯定|明确|改[回成为到用]|恢复|保持|"
    r"镀层厚度|镀层|电镀|厚度|材质|材料|颜色|单价|价格|交期|货期|起订量?|链长|长度|克重|重量|容量|尺寸|石料|锆石|珍珠|"
    r"寄出|寄|发出|就是|等于|但是|但|不过|每[只对件个条]|[加涨减降]价?[到了]?(?=#)|"
    r"[按照用做到改回请要是的了就也都给为和跟吧哦啊呢哈嗯前]")
_EN = (
    r"stainless(?: steel)?|no problem|not a problem|don't worry|no change|unchanged|still|stays?|remains?|go ahead|go with|go(?:es)? up by|go back to|as agreed|signed? off|"
    r"changed?(?: it)?(?: back)? to|instead|okay|ok|yes|yeah|sure|confirm(?:ed)?|agreed?|accept(?:ed)?|approved?|fine|good|great|perfect|"
    r"received|understood|noted|thanks|thank you|hello|hi|dear|please|we|our|us|you|your|i|it|this|that|these|is|are|be|the|a|an|"
    r"of|for|in|on|at|with|and|but|to|as|by|will|we'll|can|do|make|made|use|using|keep|kept|need|want|must|should|have|has|now|already|"
    r"per|each|bulk|production|proceed|start|arrange|order|style|item|sent|ship(?:ped)?|plating|plated|thickness|chain|length|long|"
    r"stones?|pearls?|material|finish|colou?r|unit|price|lead|time|moq|minimum|quantity|deliver(?:y|ed)?|(?:extra|more)(?=\s*#)|(?<=#)\s*(?:extra|more)")
_VERSION = r"第[一二三四五六七八九\d]+版(?:样品?)?|(?:samples?|样品?)?\s*(?<![a-z])v\s?\d+\s*(?:samples?|样品?)?"
_PRAISE = (r"很?漂亮|好看|满意|喜欢|对了|很|不错|样品?|looks?|lovely|beautiful|nice|happy|love|very|so|really|right|all|samples?")

_BASE = rf"(?:{_ZH})|\b(?:{_EN})\b"
KNOWN = re.compile(_BASE)
# A client who approves a sample may also praise it.
KNOWN_IN_APPROVAL = re.compile(rf"{_BASE}|(?:{_PRAISE})(?![a-z])")
_WORD = re.compile(r"[a-z\u3400-\u9fff]")
_CLAUSE = re.compile(r"(?:[^,、。!?;:\n.]|\.(?=\d))+")


def left_over(text: str, understood: list[tuple[int, int]], approval: bool = False) -> list[str]:
    """The clauses that hold an unknown word. `understood` are the spans already turned into values or answers."""
    plain = normal(text)
    chars = list(re.sub(_VERSION, lambda m: " " * len(m[0]), plain))
    for start, end in understood:
        chars[start:end] = "#" * (end - start)
    known = KNOWN_IN_APPROVAL if approval else KNOWN
    rest = known.sub(lambda m: "\0" * len(m[0]), "".join(chars))
    return [text[m.start():m.end()].strip(" .") for m in _CLAUSE.finditer(plain) if _WORD.search(rest, *m.span())]
