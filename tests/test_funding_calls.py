"""Funding routing and publication regressions. No live requests, external tools or credentials."""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json

import pytest

from scripts import funding_calls as f
from scripts import public_snapshot as pub

NOW = datetime(2026, 12, 19, 5, 0, tzinfo=timezone.utc)
ANNOUNCEMENT = "关于发布国家重点研发计划“测试方向”2026年度申报指南的通知"
NSFC = "grant_nsfc_guides"
PORTAL = "grant_most_service"
LINK = "https://service.most.gov.cn/kjjh_tztg_all/20261212/99999.html"
WINDOW = "网上填报申报书的受理时间为2026年12月14日8:00至2027年1月11日16:00。"


def official(sid="hb", ok=True):
    name, region, kind, url, _ = f.INDEXES[sid]
    return dict(id=sid, name=name, url=url, region=region, kind=kind, ok=ok, links=1, count=1)


def item(sid="hb", title="关于组织申报2027年省自然科学基金项目的通知"):
    src = official(sid)
    path = {"hb": "202612/t20261212_9876543.shtml", "fj": "202612/t20261212_7000000.htm"}
    return dict(url=src["url"] + path[sid], source=sid, title=title, org=src["name"],
                region=src["region"], date="2026-12-12", branch="provfund")


def gather(results, before=None, day=0, interval=None):
    return f.build_index({}, {"calls": before} if before else {}, None, NOW + timedelta(days=day),
                         results=results, clock_fetch=lambda *_: interval or {})


def automatic(p):
    return [x for x in p["items"] if x.get("source")]


@pytest.mark.parametrize("title,origin,branch", [
    (ANNOUNCEMENT, NSFC, "rd"),
    ("申报国家科技重大专项2027年度项目指南", PORTAL, "major"),
    ("2027年度国家自然科学基金国际合作项目指南", NSFC, "nsfc"),
    ("2027年度国家自然科学基金深圳联合基金重大专项项目指南", NSFC, "nsfc"),
    ("关于组织申报2027年省自然科学基金项目的通知", "province", "provfund"),
    ("关于组织申报2026年度省重点研发计划指导类项目的通知", "province", "provrd"),
    ("关于发布省科技特派团专项申报指南", "province", "special"),
    ("关于组织申报市重点研发计划的通知", "city", "city"),
    ("光电全国重点实验室开放基金申请指南", "lab", "nationlab"),
    ("储能与动力电池湖北省重点实验室开放基金项目指南", "lab", "provlab"),
    ("城市水环境教育部重点实验室开放基金申报通知", "lab", "provlab"),
    ("青岛市智能感知重点实验室开放课题申请指南", "lab", "citylab"),
    ("上海市智能感知重点实验室开放课题申请指南", "lab", "provlab"),
    ("交叉研究平台开放基金申报通知", "lab", "otherlab"),
    ("关于转发" + ANNOUNCEMENT, "province", ""),
    ("转发2027年国家自然科学基金申报通知", "city", ""),
    ("关于征求国家重点研发计划项目申报指南意见的通知", PORTAL, ""),
    ("关于国家科技重大专项项目申报答辩安排的通知", PORTAL, ""),
    ("2026年度省自然科学基金拟立项项目申报公示", "province", ""),
    ("本年度重点研发计划申报意向征集", "province", ""),
    ("关于组织申报省重点实验室建设项目", "province", ""),
    ("关于组织申报全国重点实验室开放基金的补充通知", "lab", ""),
    ("关于组织申报省自然科学基金项目延期的通知", "province", ""),
    ("基金依托单位注册申请通知", NSFC, ""),
    ("2026年省科技计划项目申报培训", "province", ""),
])
def test_classification(title, origin, branch):
    assert f.classify(title, origin) == branch


def test_national_portal_reads_title_and_click_without_executing_markup():
    el = """<div title="{}" onclick="openW('/kjjh_tztg_all/20261212/99999.html')">2026-12-12</div>""".format(ANNOUNCEMENT)
    rows = f.most_rows((el + el).encode(), NOW)
    assert rows == [dict(url=LINK, date="2026-12-12", title=ANNOUNCEMENT)]
    with pytest.raises(ValueError):
        f.most_rows(el.replace("2026-12-12", "2027-01-03"), NOW)
    with pytest.raises(ValueError):
        f.most_rows(el.replace("openW(", "ignored("), NOW)
    with pytest.raises(ValueError):
        f.most_rows(el.replace("/kjjh_", "https://unrelated.invalid/kjjh_"), NOW)


def test_only_verified_public_links():
    assert f.allowed_article(PORTAL, LINK.replace("service.", "service2."))
    for bad in (LINK + "?x=2", LINK + "#page", LINK.replace("service.", "other."), LINK + ".zip", "javascript:void(0)"):
        assert not f.allowed_article(PORTAL, bad)
    assert not f.allowed_article("hb", LINK)
    assert not f.allowed_article(PORTAL, "https://service.most.gov.cn/login")


def test_new_provincial_call_and_link_count_are_separate():
    raw = item()
    one = '<li><a href="{url}">{title}</a> 2026-12-12</li>'.format(**raw)
    two = one.replace("9876543", "9876544").replace(raw["title"], "关于科技人员交流培训的通知")
    got, n = f.parse_index("hb", one + one + two, NOW)
    assert n == 2 and got == [raw]
    assert f.parse_index("hb", two, NOW) == ([], 1)
    with pytest.raises(ValueError):
        f.parse_index("hb", "<h1>本页无法访问</h1>", NOW)
    with pytest.raises(ValueError):
        f.parse_index("hb", one.replace(raw["title"], "---"), NOW)


def test_explicit_clock_and_dates_without_inventing_a_time():
    one = f.read_interval("<p>" + WINDOW + "</p><p>推荐单位于2027年1月15日16:00前统一确认。</p>")
    assert (one["startTime"], one["due"], one["time"]) == ("08:00", "2027-01-11", "16:00")
    assert f.read_interval("网上申报时间：2026年12月30日至2027年1月5日。")["time"] == ""
    lab = f.read_lab_deadline("本年度开放课题申请书提交截止日期为2027年1月5日；")
    assert lab["due"] == "2027-01-05" and not lab["time"]
    assert not f.read_lab_deadline("本年度开放课题申请书提交截止日期为2027年1月5日；另寄证明材料截止日期按邮戳计算。")
    assert not f.read_lab_deadline("申请书提交截止时间为2027年1月5日前。")


@pytest.mark.parametrize("text", [
    WINDOW + "先提交预申请。", WINDOW + WINDOW.replace("1月11", "1月12"),
    WINDOW.replace("1月11日", "2月31日"), WINDOW.replace("16:00", "27:00"),
    WINDOW.replace("2027", "2025"), "推荐单位确认截止日期为2027年1月15日。",
    "<script>" + WINDOW + "</script>", "2027年1月15日正式执行。",
])
def test_no_fake_dates(text):
    assert f.read_interval(text) == {}


def test_zero_empty_portal_is_not_a_success():
    goods = dict(sources=[dict(site_id=PORTAL, ok=True, item_count=0)], items=[])
    assert all(not status["ok"] for status, _ in f.national_rows(goods, NOW))
    goods["sources"][0]["item_count"] = 1
    goods["items"] = [dict(site_id=PORTAL, site_name="国家科技管理信息系统",
                           url=LINK, title=ANNOUNCEMENT, published_at="2026-12-11T16:00:00Z")]
    state, rows = next(e for e in f.national_rows(goods, NOW) if e[0]["id"] == PORTAL)
    assert state["ok"] and rows[0]["branch"] == "rd" and rows[0]["date"] == "2026-12-12"


def test_mirrors_and_forwarded_links_have_one_owner():
    editorial = f.read_guides()["items"]
    entry = next(x for x in editorial if x["id"] == "cycle")
    assert f.key_url(entry["url"]) in f.links_for(entry)
    assert entry["schools"]["nwu"]["url"] in f.links_for(entry)
    dupe = {**item(), "url": entry["other"][0][1]}
    assert not automatic(gather([(official(), [dupe])]))
    two = gather([(official(), [item(), item()]), (official("fj"), [item("fj")])])
    assert len(automatic(two)) == 2 and len(set(x["region"] for x in automatic(two))) == 2


def test_failures_hold_the_last_success_and_stale_uncertainty():
    src = [(official(), [item()])]
    a = gather(src, interval=f.read_interval(WINDOW))
    previous = automatic(a)[0]
    assert previous["due"] == "2027-01-11"
    b = gather([(official(ok=False), [])], a, 1)
    assert automatic(b) == [previous]
    assert b["sources"][0]["last_success"] == a["checked"] != b["checked"]
    assert not b["sources"][0]["ok"]
    c = gather(src, b, 2)
    assert automatic(c)[0]["needs_check"]
    d = gather(src, c, 3, f.read_interval(WINDOW))
    assert not automatic(d)[0].get("needs_check")
    assert previous["id"] == automatic(d)[0]["id"]
    assert not automatic(gather([(official(), [])], a, 380))


def test_unverified_and_outdated_notices():
    a = gather([(official(), [item()])])
    assert "due" not in automatic(a)[0]
    assert not automatic(gather([(official(), [{**item(), "date": "2023-05-01"}])]))
    assert not automatic(gather([(official(ok=False), [])], a, 62))


def test_new_data_and_legacy_grants_safe_for_publication():
    payload = gather([(official(), [item()])])
    assert f.verify(payload)
    pub.safe_tree(payload)
    old = {"items": [{"title": "旧版通知"}], "total_items": 1}
    assert pub.valid_section("latest-grants-24h", old)
    assert pub.valid_section("latest-grants-24h", {**old, "calls": payload})
    for field, val in [("due", "2099-03-01"), ("url", LINK), ("note", "unreviewed")]:
        copied = deepcopy(payload)
        copied["items"][0][field] = val
        with pytest.raises(ValueError):
            f.verify(copied)
    for field, val in [("url", "https://unrelated.invalid/"), ("branch", "rd"), ("unreviewed_html", "unapproved")]:
        copied = deepcopy(payload)
        automatic(copied)[0][field] = val
        with pytest.raises(ValueError):
            f.verify(copied)


def test_real_register_and_reader_have_matching_categories():
    root = Path(__file__).resolve().parents[1]
    snap = json.loads((root / "data" / "latest-grants-24h.json").read_text("utf8"))["calls"]
    assert f.verify(snap)
    assert {s["id"] for s in snap["sources"]} == f.NATIONAL | set(f.INDEXES)
    assert len(snap["sources"]) == len(f.INDEXES) + len(f.NATIONAL)
    assert set(x["branch"] for x in snap["items"]) <= f.BRANCHES
    assert set(x["branch"] for x in snap["items"]) >= {"nsfc", "rd", "major", "city", "nationlab", "provlab", "provfund"}
    assert "funding-browser.js" in (root / "app" / "sw.js").read_text("utf8")

@pytest.mark.parametrize("title,kind,expected", [
    ("2026年国家社会科学基金年度项目申报公告", "nation", "nssfc"),
    ("国家社科基金重大项目招标公告", "nation", "nssfc"),
    ("2026年全国教育科学规划年度项目申报公告", "nation", "education"),
    ("2027年国家社科基金教育学项目申报公告", "nation", "education"),
    ("征集2027年全国教育科学规划项目选题建议的通知", "nation", ""),
    ("国家社科基金重大项目拟立项名单公示", "nation", ""),
    ("关于组织申报2026年省人文社会科学项目的通知", "province", "provsocial"),
    ("关于组织申报2027年度高等院校外语教学研究项目的通知", "province", "provsocial"),
    ("关于申报市软科学研究计划项目的通知", "city", "city"),
    ("关于申报省自然科学基金项目的通知", "city", ""),
    ("关于转发省重点研发计划项目的申报通知", "city", ""),
    ("关于组织申报2027年度省科技计划项目的通知", "province", "special"),
    ("关于组织推荐国家重点研发计划项目的通知", "province", ""),
    ("征集国家重点研发计划项目指南建议的通知", "grant_most_service", ""),
    ("关于开展国家社科基金申报培训的通知", "nation", ""),
    ("省级社科基金申报工作即将启动的预告", "province", ""),
    ("全国重点实验室2027年度开放课题申请通知", "lab", "nationlab"),
    ("上海市重点实验室2027年度开放基金申报指南", "lab", "provlab"),
    ("青岛市重点实验室2027年度开放基金申报指南", "lab", "citylab"),
    ("实验室建设项目申报公告", "lab", ""),
    ("实验室开放基金拟立项名单公示", "lab", ""),
])
def test_humanities_regions_and_labs(title, kind, expected):
    assert f.classify(title, kind) == expected


def test_equivalent_official_zhejiang_urls_cannot_double_count():
    entry = next(x for x in f.read_guides()["items"] if x["id"] == "zj-humanities")
    src = official("zj_socio")
    listed = dict(url=entry["other"][0][1], title="关于开展2027年浙江省哲学社会科学规划重大(冷门绝学)课题申报的通知",
                  org=src["name"], region=src["region"], source=src["id"], branch="provsocial", date="2026-12-15")
    assert f.key_url(listed["url"]) in f.links_for(entry)
    assert f.allowed_article(src["id"], listed["url"])
    assert not automatic(gather([(src, [listed])]))


def test_all_provincial_regions_have_a_verified_government_or_association_catalogue():
    regions = {region for _, region, kind, _, _ in f.INDEXES.values() if kind in ("province", "city")}
    assert regions == set("北京 天津 河北 山西 内蒙古 辽宁 吉林 黑龙江 上海 江苏 浙江 安徽 福建 江西 山东 河南 湖北 湖南 广东 广西 海南 重庆 四川 贵州 云南 西藏 陕西 甘肃 青海 宁夏 新疆".split())
    entries = f.read_guides()["items"]
    assert set(k for x in entries for k in x["fields"]) == f.DISCIPLINES
    assert all(x["fields"] and (x.get("due") or x.get("rolling")) for x in entries)
    assert not ({"provsocial", "nssfc", "ministry", "education"} - {x["branch"] for x in entries})


def test_same_city_project_title_in_two_cities_is_not_a_duplicate():
    text = "关于申报市科技计划项目的通知"
    a, b = official("cqing"), official("cjin")
    one = dict(source="cqing", org=a["name"], region="山东", title=text, branch="city", date="2026-12-17",
               url="https://qdstc.qingdao.gov.cn/kjdt/tzgg/202612/t20261217_98171.shtml")
    two = dict(source="cjin", org=b["name"], region="山东", title=text, branch="city", date="2026-12-17",
               url="https://jnsti.jinan.gov.cn/col/col13061/art/2026/art_"+"e"*32+".html")
    assert len(automatic(gather([(a, [one]), (b, [two])]))) == 2


def test_legacy_chinese_script_and_nanjing_permalink_date():
    data = '<li>2026-12-17<a href="/20422/20451/20454/content_123456.html">关于组织申报市科技计划项目的通知</a></li>'
    rows, count = f.parse_index("cyy", data.encode("gb18030"), NOW)
    assert count == 1 and rows[0]["region"] == "湖南"
    assert rows[0]["title"].startswith("关于") and rows[0]["branch"] == "city"
    html = '<a href="/njskxjswyh/202609/t20260909_5907524.html">关于组织申报2026年度南京市软科学研究计划项目的通知</a>'
    rows, count = f.parse_index("cnj", html, NOW)
    assert rows[0]["date"] == "2026-09-09" and count == 1


def test_budget_and_redirect_limits(monkeypatch):
    from contextlib import nullcontext
    from requests.exceptions import ReadTimeout
    called = []
    def reader(session, url):
        called.append(url)
        if len(called) == 1:
            raise ReadTimeout()
        return b'<html></html>'
    monkeypatch.setattr(f, "public_file", reader)
    first, _ = f.fetch_index("hb", nullcontext, NOW, 0)
    assert not first["ok"] and not called
    again, _ = f.fetch_index("hb", nullcontext, NOW)
    assert not again["ok"] and len(called) == 2
    assert set(again) == {"id", "name", "region", "kind", "url", "ok"}


def test_new_call_must_still_be_valid_if_it_falls_off_the_first_page():
    before = gather([(official(), [item()])], interval=f.read_interval(WINDOW))
    stale = gather([(official(), [])], before, day=9)
    assert automatic(stale)[0]["needs_check"]
    older = deepcopy(before)
    automatic(older)[0]["title"] = "关于组织省自然科学基金项目结题验收的通知"
    assert not automatic(gather([(official(), [])], older, day=1))
    faulty = deepcopy(before)
    faulty["sources"].append(deepcopy(faulty["sources"][0]))
    with pytest.raises(ValueError):
        f.verify(faulty)


def test_reviewed_school_notices_in_reader_and_source_match():
    data = Path(__file__).resolve().parents[1] / "data/latest-grants-24h.json"
    payload = json.loads(data.read_text(encoding="utf-8"))["calls"]
    assert f.verify(payload)
    rows = [r for r in payload["items"] if r.get("schools")]
    assert {r["id"] for r in rows} >= {"renew", "rdobs", "cycle"}
    assert all(r.get("reviewed") for r in rows)
    row = next(r for r in rows if r["id"] == "renew")
    row["schools"]["ustb"]["registration"]["due"] = "2026-12-22"
    with pytest.raises(ValueError, match="changed during collection"):
        f.verify(payload)


@pytest.mark.parametrize("bad", [
    {"url": "https://example.org/notice"}, {"url": "https://x.edu.cn/a?private=1"},
    {"time": "25:00"}, {"due": "2027-01-25", "time": "17:00"},
    {"registration": {"kind": "brief", "due": "2026-12-15", "desc": "登记"}},
    {"registration": {"kind": "brief", "due": "2027-01-24", "desc": "登记"}},
    {"registration": {"kind": "brief", "due": "2026-12-23", "exclusive": True, "time": "16:00", "desc": "登记"}},
    {"registration": {"kind": "intent", "due": "2026-12-23", "desc": ""}},
    {"registration": {"kind": "other", "due": "2026-12-23", "desc": "登记"}},
])
def test_campus_notice_requires_official_link_and_ordered_real_dates(bad):
    row = next(r for r in f.read_guides()["items"] if r["id"] == "renew")
    f.verify_schools(row)
    row["schools"]["ustb"].update(bad)
    with pytest.raises(ValueError):
        f.verify_schools(row)


def test_early_only_form_must_have_its_own_date_and_no_invented_campus_clock():
    row = next(r for r in f.read_guides()["items"] if r["id"] == "renew")
    school = row["schools"]["ecnu"]
    assert not school.get("due")
    assert school["registration"]["time"] == "12:00"
    f.verify_schools(row)
    school["time"] = "16:00"
    with pytest.raises(ValueError):
        f.verify_schools(row)
    del school["time"], school["registration"]
    with pytest.raises(ValueError):
        f.verify_schools(row)
