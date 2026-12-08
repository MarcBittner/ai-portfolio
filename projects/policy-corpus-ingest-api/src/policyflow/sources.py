"""Three bundled feeds, one per layout a collector meets: a gazette HTML page, a ministry
notice board in plain text, a regulator RSS feed. Every notice is synthetic and invented for
this demo; document numbers, figures and wording are not real."""

HTML_GAZETTE = """<html><body>
<div class="item"><h2 class="title">国务院办公厅关于加快半导体制造装备自主化的若干措施</h2>
<span class="pubdate">2026-11-18</span><span class="org">国务院办公厅</span><span class="no">国办发〔2026〕41号</span>
<div class="content"><p>为提升产业链供应链韧性，国家将设立规模为500亿元的专项基金，支持光刻、刻蚀和薄膜沉积设备研发。</p>
<p>2027年6月30日前，各省份应提交本地区设备首台套应用清单。</p></div></div>
<div class="item"><h2 class="title">国务院关于进一步规范光伏行业产能调控的通知</h2>
<span class="pubdate">2026-11-21</span><span class="org">工业和信息化部</span><span class="no">国发〔2026〕17号</span>
<div class="content"><p>新建多晶硅项目须符合能耗限额标准，未达标产能须在2027年底前完成整改，逾期将限制并网。</p></div></div>
<div class="item"><h2 class="title">关于完善地方政府专项债券项目管理的意见</h2>
<span class="pubdate">2026-11-25</span><span class="org">财政部</span><span class="no">财预〔2026〕88号</span>
<div class="content"><p>2027年新增专项债券额度拟安排4.2万亿元，重点投向城市更新和保障性住房，禁止用于楼堂馆所建设。</p></div></div>
</body></html>"""

TEXT_NOTICES = """标题：商务部关于调整新能源汽车出口许可管理的通知
发布机构：商务部
日期：2026-11-19
文号：商办贸函〔2026〕203号

自2027年1月1日起，纯电动乘用车出口实行许可证管理，企业须提交整车安全与数据合规承诺书，许可证有效期为6个月。
====
标题：国家互联网信息办公室关于修订数据出境安全评估办法的公告
发布机构：国家互联网信息办公室
日期：2026-11-23
文号：国家网信办公告〔2026〕9号

年度出境个人信息不足10万人的，可通过标准合同备案替代安全评估。涉及重要数据的，仍须申报安全评估，审核期限为45个工作日。
====
标题：关于稀土相关物项出口管制的公告
发布机构：商务部
日期：2026-11-26
文号：商务部公告〔2026〕31号

对部分中重稀土磁材实施出口许可，申请材料须载明最终用户和最终用途，未经许可不得转口。"""

RSS_REGULATOR = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>regulator notices</title>
<item><title>中国人民银行关于做好房地产项目融资支持工作的通知</title>
<pubDate>2026-11-24</pubDate><author>中国人民银行</author><guid>银发〔2026〕152号</guid>
<description>对已纳入白名单的在建住宅项目，银行应在10个工作日内完成审批，并通过专户监管预售资金，贷款利率可下调25个基点。</description></item>
<item><title>国务院办公厅关于加快半导体制造装备自主化的若干措施 </title>
<pubDate>2026-11-18</pubDate><author>国务院办公厅</author><guid>国办发〔2026〕41号</guid>
<description>为提升产业链供应链韧性，国家将设立规模为500亿元的专项基金，支持光刻、刻蚀和薄膜沉积设备研发。2027年6月30日前，各省份应提交本地区设备首台套应用清单。</description></item>
<item><title>国家互联网信息办公室关于生成式人工智能服务备案管理的通知</title>
<pubDate>2026-11-27</pubDate><author>国家互联网信息办公室</author><guid>国信办通〔2026〕12号</guid>
<description>面向公众提供服务的大模型应在上线前完成备案，提交训练数据来源说明和安全评估报告；备案信息每半年更新一次。</description></item>
</channel></rss>"""

SOURCES = {
    "gazette-html": {"label": "Gazette page (HTML)", "format": "html", "body": HTML_GAZETTE},
    "ministry-board-text": {"label": "Ministry notice board (plain text)", "format": "text",
                            "body": TEXT_NOTICES},
    "regulator-rss": {"label": "Regulator feed (RSS)", "format": "rss", "body": RSS_REGULATOR},
}
