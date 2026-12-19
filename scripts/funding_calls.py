"""Public project notices. Programme, applicant geography and host lab are separate axes."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from time import monotonic
from urllib.parse import urljoin, urlsplit


BEIJING = timezone(timedelta(hours=8))
DISCIPLINES = {"math", "chemistry", "engineering", "information", "resources", "earth", "bio", "agro",
               "economy", "society", "humanities", "education", "arts", "general"}
BRANCHES = {"nsfc", "rd", "major", "nssfc", "education", "ministry",
            "provfund", "provrd", "provsocial", "special", "city",
            "nationlab", "provlab", "citylab", "otherlab"}
REVIEWED = Path(__file__).with_name("funding-reviewed.json")
MOST = "https://service.most.gov.cn/"
MOST_HOSTS = {"service.most.gov.cn", "service2.most.gov.cn"}
NATIONAL = {"grant_most_service", "grant_nsfc_guides"}
# Only audited public indexes. Restrict detail links to each directory's article path.
# Region names are the issuing jurisdiction, not a residency or eligibility verdict.
INDEXES = {
    "cqing": ("青岛市科技局", "山东", "city", "https://qdstc.qingdao.gov.cn/kjdt/tzgg/", r"/kjdt/tzgg/\d{6}/t\d{8}_\d+\.shtml"),
    "cjin": ("济南市科技局", "山东", "city", "https://jnsti.jinan.gov.cn/", r"/col/col13061/art/\d{4}/art_[a-f0-9]{32}\.html"),
    "cnn": ("南宁市科技局", "广西", "city", "https://kjj.nanning.gov.cn/tzgg/tz/", r"/tzgg/tz/\d{4}/t\d+\.html"),
    "cgl": ("桂林市科技局", "广西", "city", "https://kjj.guilin.gov.cn/xxgk/tzgg/", r"/xxgk/tzgg/t\d+\.shtml"),
    "cnc": ("南昌市科技创新局", "江西", "city", "https://kjj.nc.gov.cn/nckjj/tztg/nav_list.shtml", r"/nckjj/tztg/\d{6}/[a-f0-9]{32}\.shtml"),
    "ccd": ("常德市科技局", "湖南", "city", "https://kjj.changde.gov.cn/kjdt/tzgg", r"/kjdt/tzgg/content_\d+"),
    "cyy": ("岳阳市科技局", "湖南", "city", "https://kjj.yueyang.gov.cn/20422/20451/20454/default.htm", r"/20422/20451/20454/content_\d+\.html"),
    "cqh": ("海南藏族自治州科技局", "青海", "city", "https://kjj.hainanzhou.gov.cn/tzgg", r"/tzgg/content_\d+"),
    "cnj": ("南京市科技局", "江苏", "city", "https://kjj.nanjing.gov.cn/", r"/njskxjswyh/\d{6}/t\d{8}_\d+\.html"),
    "gs_socio": ("甘肃省社科联 · 社科项目", "甘肃", "province", "https://www.gsskl.gov.cn/html/cid/40.html", r"/show/id/\d+\.html"),
    "huse": ("湖南科技学院理学院", "湖南", "lab", "https://www.huse.edu.cn/lxy/kxyj/kydt.htm", r"/lxy/info/1036/\d+\.htm"),
    "ln": ("辽宁省科技厅", "辽宁", "province", "https://kjt.ln.gov.cn/kjt/tztg/gztz/index.shtml", r"/kjt/tztg/gztz/\d{16,22}/index\.shtml"),
    "jl": ("吉林省科技厅", "吉林", "province", "https://kjt.jl.gov.cn/xwzx/tzgg/", r"/xwzx/tzgg/\d{6}/t\d{8}_\d+\.html"),
    "bj": ("北京市科委、中关村管委会", "北京", "province", "https://kw.beijing.gov.cn/zwgk/tzgg/", r"/zwgk/(?:tzgg|zcwj)/\d{6}/t\d{8}_\d+\.html"),
    "zj": ("浙江省科技厅", "浙江", "province", "https://kjt.zj.gov.cn/", r"/col/col1229225203/art/\d{4}/art_[a-f0-9]{32}\.html"),
    "qh": ("青海省科技厅", "青海", "province", "https://kjt.qinghai.gov.cn/", r"/content/show/id/\d+"),
    "xz": ("西藏自治区科技厅", "西藏", "province", "https://sti.xizang.gov.cn/", r"/xxgk/fdzdgk/tzgg/\d{6}/t\d{8}_\d+\.html"),
    "hen": ("河南省科技厅", "河南", "province", "https://kjt.henan.gov.cn/tzgg/", r"/\d{4}/\d{2}-\d{2}/\d+\.html"),
    "xj": ("新疆维吾尔自治区科技厅", "新疆", "province", "https://kjt.xinjiang.gov.cn/kjt/c100264/common_list.shtml", r"/kjt/c100264/\d{6}/[a-f0-9]{32}\.shtml"),
    "nx": ("宁夏回族自治区科技厅", "宁夏", "province", "https://kjt.nx.gov.cn/kjdt/tzgg/", r"/kjdt/tzgg/\d{6}/t\d{8}_\d+\.html"),
    "yn": ("云南省科技厅", "云南", "province", "https://kjt.yn.gov.cn/xwdt/tzgg/", r"/xwdt/tzgg/\d{6}/t\d{8}_\d+\.html"),
    "gzp": ("贵州省科技厅", "贵州", "province", "https://kjt.guizhou.gov.cn/xwzx/tzgg_73876/", r"/xwzx/tzgg_73876/\d{6}/t\d{8}_\d+\.html"),
    "sc": ("四川省科技厅", "四川", "province", "https://kjt.sc.gov.cn/kjt/gstz/newschild.shtml", r"/kjt/gstz/\d{4}/\d{1,2}/\d{1,2}/[a-f0-9]{32}\.shtml"),
    "hai": ("海南省科技厅", "海南", "province", "https://dost.hainan.gov.cn/xxgk/tzgg/", r"/xxgk/(?:xxgkzl/xxgkml|tzgg)/\d{6}/t\d{8}_\d+\.html"),
    "js": ("江苏省科技厅", "江苏", "province", "https://kxjst.jiangsu.gov.cn/col/col82540/index.html", r"/art/\d{4}/\d{1,2}/\d{1,2}/art_82540_\d+\.html"),
    "nmg": ("内蒙古自治区科技厅", "内蒙古", "province", "https://kjt.nmg.gov.cn/kjdt/tzgg/", r"/kjdt/tzgg/\d{6}/t\d{8}_\d+\.html"),
    "sxj": ("山西省科技厅", "山西", "province", "https://kjt.shanxi.gov.cn/xxgk/zfxxgkml/azt_11688/tzgg_11716/", r"/xxgk/zfxxgkml/(?:acs_11737/[a-z0-9_]+|azt_11688/tzgg_11716)/\d{6}/t\d{8}_\d+\.shtml"),
    "heb": ("河北省科技厅", "河北", "province", "https://kjt.hebei.gov.cn/hebkjt/xwzx15/tzgg35/index.html", r"/hebkjt/xwzx15/tzgg35/(?:sttz15|bwtz94)/\d{16,22}/index\.html"),
    "js_socio": ("江苏宣传网 · 社科工作", "江苏", "province", "https://www.jsxc.gov.cn/zxsk/tzgg/", r"/zxsk/tzgg/\d{6}/t\d{8}_\d+\.shtml"),
    "nopss": ("全国哲学社会科学工作办公室", "", "nation", "https://www.nopss.gov.cn/GB/219469/index.html", r"/n1/\d{4}/\d{4}/c\d+-\d+\.html"),
    "onse": ("全国教育科学规划领导小组办公室", "", "nation", "https://onsgep.moe.edu.cn/tzgg", r"/post/view/\d+"),
    "zj_socio": ("浙江省社科联", "浙江", "province", "https://www.zjskw.gov.cn/", r"/col/col122951628[78]/art/\d{4}/art_[a-f0-9]{32}\.html"),
    "fs": ("佛山市科技局", "广东", "city", "https://fskjj.foshan.gov.cn/2018/tzgg/index.html", r"/2018/tzgg/content/post_\d+\.html"),
    "xx": ("新乡市科技局", "河南", "city", "https://kjj.xinxiang.gov.cn/xwzx/tzgg/index.html", r"/xwzx/tzgg/\d+\.html"),
    "gy": ("贵阳市科技局", "贵州", "city", "https://kjj.guiyang.gov.cn/zfxxgk/fdzdgknr/tzgg/", r"/zfxxgk/fdzdgknr/tzgg/\d{6}/t\d{8}_\d+\.html"),
    "ls": ("拉萨市科技局", "西藏", "city", "https://kjj.lasa.gov.cn/keji/tggs/common_list.shtml", r"/keji/tggs/\d{6}/[0-9a-f]{32}\.shtml"),
    "xa": ("西安市科技局", "陕西", "city", "https://xakj.xa.gov.cn/kjdt/tzgg/1.html", r"/kjdt/tzgg/\d{15,22}\.html"),
    "baoji": ("宝鸡市科技局", "陕西", "city", "https://kjj.baoji.gov.cn/col2190/col2194/", r"/col2190/col2194/\d{6}/t\d{8}_\d+\.html"),
    "yanan": ("延安市科技局", "陕西", "city", "https://kjj.yanan.gov.cn/xwzx/tzgg/1.html", r"/xwzx/tzgg/\d{15,22}\.html"),
    "my": ("绵阳市科技局", "四川", "city", "https://kjj.my.gov.cn/myskjj/c100554/list.shtml", r"/myskjj/c100554/\d{6}/[a-f0-9]{32}\.shtml"),
    "bt": ("包头市科技局", "内蒙古", "city", "https://kjj.baotou.gov.cn/dtyw/tzgg/", r"/dtyw/tzgg/\d{6}/t\d{8}_\d+\.html"),
    "hz": ("杭州市科技局", "浙江", "city", "https://kj.hangzhou.gov.cn/", r"/col/col1693961/art/\d{4}/art_[a-f0-9]{32}\.html"),
    "nb": ("宁波市科技局", "浙江", "city", "https://kjj.ningbo.gov.cn/", r"/tzgg/art/\d{4}/art_[a-f0-9]{32}\.html"),
    "wz": ("温州市科技局", "浙江", "city", "https://wzkj.wenzhou.gov.cn/", r"/col/col1229203966/art/\d{4}/art_[a-f0-9]{32}\.html"),
    "shmed": ("上海科技大学", "上海", "lab", "https://shanghaitech.edu.cn/1482/list.htm", r"/\d{4}/\d{4}/c1482a\d+/page\.htm"),
    "gxnu": ("广西师范大学多源信息挖掘与安全重点实验室", "广西", "lab", "https://mims.gxnu.edu.cn/kfjj/list.htm", r"/\d{4}/\d{4}/c6728a\d+/page\.htm"),
    "endo": ("山东第一医科大学内分泌糖脂代谢与脑老化教育部重点实验室", "山东", "lab", "https://elb.sdfmu.edu.cn/xwgg.htm", r"/info/1051/\d+\.htm"),
    "lzu": ("兰州大学大气科学学院", "甘肃", "lab", "https://atmos.lzu.edu.cn/html/dqxy/lddqxy/shouye/tongzhigg/index.html", r"/html/dqxy/lddqxy/shouye/tongzhigg/\d+\.html"),
    "sxau": ("山西农业大学", "山西", "lab", "https://news.sxau.edu.cn/ndgg.htm", r"/info/(?:1058|1022)/\d+\.htm"),
    "cau": ("中国农业大学动物医学院", "北京", "lab", "https://cvm.cau.edu.cn/", r"/art/\d{4}/\d{1,2}/\d{1,2}/art_41942_\d+\.html"),
    "hb": ("湖北省科技厅", "湖北", "province", "https://kjt.hubei.gov.cn/kjdt/tzgg/", r"/kjdt/tzgg/\d{6}/t\d{8}_\d+\.shtml"),
    "hlj": ("黑龙江省科技厅", "黑龙江", "province", "https://kjt.hlj.gov.cn/kjt/c113905/common_list.shtml", r"/kjt/c113905/\d{6}/c\d+_\d+\.shtml"),
    "fj": ("福建省科技厅", "福建", "province", "https://kjt.fj.gov.cn/xxgk/tzgg/", r"/xxgk/tzgg/\d{6}/t\d{8}_\d+\.htm"),
    "gd": ("广东省科技厅", "广东", "province", "https://gdstc.gd.gov.cn/zwgk_n/tzgg/index.html", r"/zwgk_n/tzgg/content/post_\d+\.html"),
    "ah": ("安徽省科技厅", "安徽", "province", "https://kjt.ah.gov.cn/kjzx/tzgg/index.html", r"/kjzx/tzgg/\d+\.html"),
    "cq": ("重庆市科技局", "重庆", "province", "https://kjj.cq.gov.cn/zwxx_176/tzgg/", r"/zwxx_176/tzgg/\d{6}/t\d{8}_\d+\.html"),
    "tj": ("天津市科技局", "天津", "province", "https://kxjs.tj.gov.cn/ZWGK4143/TZGG2079/", r"/ZWGK4143/TZGG2079/\d{6}/t\d{8}_\d+\.html"),
    "sx": ("陕西省科技厅", "陕西", "province", "https://kjt.shaanxi.gov.cn/kjdt/tzgg/", r"/kjdt/tzgg/\d{6}/t\d{8}_\d+\.html"),
    "sh": ("上海市科委", "上海", "province", "https://stcsm.sh.gov.cn/zwgk/kyjhxm/xmsb/index.html", r"/zwgk/kyjhxm/xmsb/\d{8}/[a-f0-9]{32}\.html"),
    "gz": ("广州市科技局", "广东", "city", "https://kjj.gz.gov.cn/xxgk/zwdt/tztg/wjgg/", r"/xxgk/zwdt/tztg/wjgg/content/post_\d+\.html"),
    "wh": ("武汉市科技创新局", "湖北", "city", "https://kjj.wuhan.gov.cn/wmfw/tzgg/tzgg_18371/", r"/wmfw/tzgg/tzgg_18371/\d{6}/t\d{8}_\d+\.html"),
    "jcut": ("荆楚理工学院科技处", "湖北", "lab", "https://kyc.jcut.edu.cn/index/tzgg.htm", r"/info/1052/\d+\.htm"),
    "photon": ("北京大学电子学院", "北京", "lab", "https://ele.pku.edu.cn/tzgg.htm", r"/info/1063/\d+\.htm"),
    "optics": ("中国科学院长春光机所", "吉林", "lab", "https://www.ciomp.ac.cn/tzgg/", r"/tzgg/\d{6}/t\d{8}_\d+\.html"),
    "ahstu": ("安徽科技工程大学", "安徽", "lab", "https://www.ahstu.edu.cn/", r"/info/1131/\d+\.htm"),
    "pole": ("武汉大学中国南极测绘研究中心", "湖北", "lab", "https://pole.whu.edu.cn/cn/", r"/cn/news/\d+\.html"),
    "xaut": ("西安理工大学旱区水工程生态环境全国重点实验室", "陕西", "lab", "https://skleh.xaut.edu.cn/", r"/info/(?:1025|1039)/\d+\.htm"),
    "qd": ("中国石油大学（华东）自动化学院", "山东", "lab", "https://auto.upc.edu.cn/22130/listm.htm", r"/\d{4}/\d{4}/c\d+a\d+/pagem\.htm"),
    "wtu": ("武汉纺织大学化学与环境工程学院", "湖北", "lab", "https://hjxy.wtu.edu.cn/xyxw/tzgg.htm", r"/info/1072/\d+\.htm"),
}
UNCERTAIN = re.compile(r"征求|征集.{0,14}(?:建议|意见|需求|选题|方向|指南)|指南建议|指南编制|指南论证|申报意向|项目储备|预告|征询|意向征集")
NON_CALL = re.compile(
    r"答辩|公示|入选名单|评审|预评|受理结果|资助结果|审批结果|已截止|立项名单|立项结果|申报结果|评选结果|认定名单|"
    r"结题|验收|中期|进展检查|项目检查|年度报告|培训|解读|宣讲|人才招聘|依托单位注册|单位注册申请|招聘|采购|中标|暂停|延期|延长|变更|更正|补充通知|撤销|终止|"
    r"抽查|遴选专家|征集专家|成果登记|科技奖励|科学技术奖|竞赛|大赛|会议|征稿|科普作品|实验室建设|实验室组建|绩效|发放|资金下达|"
    r"遴选.*机构|保险保费|保险产品|项目库|需求清单|科技型企业|子基金|入库企业|高新技术企业|遴选.*平台")
ACTION = re.compile(r"申请(?:通知|指南|公告|工作)|申报|项目指南|课题指南|开放申请|受理.*申请|申请.*项目")
RD = re.compile(r"国家重点研发(?:计划|专项)|国家重点研究开发计划")
MAJOR = re.compile(r"国家科技重大专项|国家重大科技专项|科技创新2030.{0,8}重大项目")
DATE = re.compile(r"(?<!\d)(20\d{2})[-年./](\d{1,2})[-月./](\d{1,2})(?:日)?(?!\d)")
MOST_ARG = re.compile(
    r"""^\s*(?:javascript:)?openW\(\s*['"](?:(?:https?:)?//(service2?\.most\.gov\.cn))?/?(kjjh_tztg_all/\d{8}/\d+\.html)['"]\s*\)\s*;?\s*$""", re.I)
MOST_PATH = re.compile(r"/kjjh_tztg_all/\d{8}/\d+\.html")


def cleaned(s):
    return " ".join(str(s or "").split()).strip()


def verified_date(groups):
    try:
        return date(*map(int, groups)).isoformat()
    except (TypeError, ValueError):
        return ""


def safe_source(link, home, pattern):
    """Never use HTML to choose a different domain, download, arbitrary query or login page."""
    try:
        if not isinstance(link, str) or re.search(r"[\s\\?#%]|[\x00-\x1f]", link):
            return ""
        p = urlsplit(urljoin(home, link))
        if p.scheme not in ("http", "https") or p.netloc != urlsplit(home).netloc:
            return ""
        return "https://" + p.netloc + p.path if re.fullmatch(pattern, p.path) else ""
    except ValueError:
        return ""


def valid_title(s):
    return 7 <= len(s) <= 180 and not re.search(r"[\x00-\x1f<>@]|https?://|[0-9]{11,}", s)


def most_rows(content, now):
    """The portal uses div title + openW(path). Read literal public paths only, never execute scripts."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(content.decode("utf-8-sig") if isinstance(content, bytes) else content, "html.parser")
    found = {}
    for el in soup.select("[title][onclick], a[title][href]"):
        title = cleaned(el["title"])
        m = MOST_ARG.fullmatch(el.get("onclick", ""))
        if m:
            url = "https://" + (m[1] or "service.most.gov.cn") + "/" + m[2]
        else:
            url = safe_source(el.get("href"), MOST, MOST_PATH)
        if not url or not valid_title(title) or not re.search("专项|项目|计划|基金|指南", title):
            continue
        d = DATE.search(el.get_text(" ", strip=True))
        posted = verified_date(d.groups()) if d else ""
        if not posted or posted > now.astimezone(BEIJING).date().isoformat():
            continue
        found.setdefault(url, {"title": title, "url": url, "date": posted})
    if not found:
        raise ValueError("No dated public notices at national portal")
    return list(found.values())


def classify(title, source):
    """Identify the programme from the call itself. Never create a local copy of a national repost."""
    t = re.sub(r"\s+", "", title)
    if UNCERTAIN.search(t) or NON_CALL.search(t):
        return ""
    if re.search(r"选题建议|指南建议|复审申请|结项|申报情况|立项情况|拟立项|项目名录|项目库入库|结果公告|申报评审专家|竞标结果|成果文库|公布.{0,30}(?:名单|决定|项目)|调整.{0,16}事项|工作动态|补助名单|申报明白卡|组织实施方案|申报材料审核|项目路演|转发|代转|预申报意向", t):
        return ""
    if source == "nation":
        if not re.search(r"项目|专项|课题|基金|教育科学规划", t):
            return ""
        if not re.search(r"申报|项目招标公告|专项招标公告|课题招标公告|项目申请公告", t):
            return ""
        if "全国教育科学规划" in t or ("教育学" in t and "社科基金" in t):
            return "education"
        if re.search(r"国家社(?:会科学|科)基金", t):
            return "nssfc"
        return ""
    if source == "province" and "关于申报" in t and "研究专项" in t and "社科" in t:
        return "provsocial"
    if not ACTION.search(t):
        return ""
    if re.search(r"开放(?:研究)?(?:基金|课题|项目)|开放性(?:课题|基金)", t):
        if "全国重点实验室" in t or "国家重点实验室" in t:
            return "nationlab"
        if re.search(r"省(?:级)?(?:[\u4e00-\u9fff]{0,22})重点实验室|教育部重点实验室|部级重点实验室|省部共建|自治区重点实验室|(?:北京|天津|上海|重庆)市.{0,18}重点实验室", t):
            return "provlab"
        if re.search(r"(?:市级?|市[\u4e00-\u9fff]{1,20})重点实验室", t):
            return "citylab"
        return "otherlab" if source == "lab" else ""
    if source == "lab":
        return ""
    if source in ("province", "city"):
        if (RD.search(t) or MAJOR.search(t) or "国家自然科学基金" in t or
                re.search(r"国家社(?:会科学|科)基金|全国教育科学规划|推荐申报|组织推荐|中央财政|科技部|国家科技|国家级|推荐.*单位|国家基金委", t) or
                ("重点专项" in t and not re.search(r"省重点|市重点|省级重点|市级重点|省科技计划|市科技计划", t))):
            return ""
        if source == "city" and re.search(r"省级|(?:省|自治区)(?:自然科学基金|科学技术)|省财政厅|申报推荐|路演评估|省科技|省重点|省自然|省科学技术厅|省社科|自治区科技|自治区重点|自治区自然|自治区科学技术厅|自治区社科", t):
            return ""
        if re.search(r"社科基金|哲学社会科学|社科规划|社科研究|教育科学规划|社科普及|教育科研|人文社会科学|人文社科|外语教师发展研究|外语教学研究", t):
            return "city" if source == "city" else "provsocial"
        if not re.search(r"自然科学基金|科研项目|科技计划|科技创新行动计划|重点研发|重点领域研发|基础研究|应用研究|科研专项|科技专项|科技特派团|揭榜挂帅|科技攻关|技术攻关|联合基金|研发计划|科技创新专项|软科学项目|科技创新项目|产学研合作项目|战略咨询研究项目|企业联合专项|软科学研究计划|科技重大专项|科研计划项目|科技创新指导性计划|科技成果转化项目", t):
            return ""
        if source == "city":
            return "city"
        if "自然科学基金" in t or "基础研究基金" in t:
            return "provfund"
        if re.search("重点(?:领域)?研发|重点研究开发", t):
            return "provrd"
        return "special"
    if MAJOR.search(t):
        return "major"
    if RD.search(t):
        return "rd"
    if source == "grant_nsfc_guides" and "重点专项" not in t and re.search("基金|项目|科学部", t):
        return "nsfc"
    return ""


def notice_title(node):
    """Prefer full visible text to a tooltip containing metadata or a truncated label."""
    tooltip = cleaned(node.get("title"))
    plain = cleaned(node.get_text(" ", strip=True))
    if not valid_title(tooltip) or re.search(r"\.\.\.|…", tooltip):
        tooltip = plain
    title = re.sub(r"^\s*(?:》|·|◆|▶|•)\s*", "", tooltip)
    if re.search(r"^.{7,150}\s+20\d{2}-\d{2}-\d{2}\s+", title):
        title = re.split(r"\s+20\d{2}-\d{2}-\d{2}\s+", title, maxsplit=1)[0]
    title = re.sub(r"^20\d{2}[-年/.]\d{1,2}(?:[-月/.]|\s+)\d{1,2}日?\s+", "", title)
    return re.sub(r"\s+20\d{2}[-年/.]\d{1,2}[-月/.]\d{1,2}日?$", "", title).strip()


def list_date(node, source_id):
    box = node.find_parent(["li", "tr"]) or node.parent
    text = cleaned(box.get_text(" ", strip=True))
    if source_id == "onse":
        match = re.match(r"(20\d\d)-(\d{1,2})\s+(\d{1,2})\b", text)
        if match:
            return verified_date(match.groups())
    if source_id == "sxj":
        match = DATE.search(node.get("title", ""))
        if match:
            return verified_date(match.groups())
    if source_id == "cnj":
        match = re.search(r"/t(20\d{2})(\d{2})(\d{2})_\d+\.html$", node.get("href", ""))
        if match:
            return verified_date(match.groups())
    dates = {verified_date(m.groups()) for m in DATE.finditer(text)}
    if len(dates) == 1 and len(text) <= 320:
        return next(iter(dates))
    if source_id == "pole":
        match = re.match(r"(\d{1,2})\s+(\d{1,2})\s+(20\d{2})\b", text)
        if match:
            return verified_date(match.groups()[::-1])
    return ""


def parse_index(source_id, content, now):
    org, region, kind, home, pattern = INDEXES[source_id]
    from bs4 import BeautifulSoup
    encoding = "gb18030" if source_id == "cyy" else "utf-8-sig"
    doc = BeautifulSoup(content.decode(encoding) if isinstance(content, bytes) else content, "html.parser")
    rows, seen = {}, set()
    for a in doc.select("a[href]"):
        link = safe_source(a["href"], home, pattern)
        title = notice_title(a)
        if source_id == "cqh":
            title = title.removeprefix("标题：").split("索引号：")[0].strip()
        if source_id == "js_socio" and re.fullmatch(r"关于申报“[^”]{2,60}研究专项”的通知", title):
            title = "江苏省社科工作 · " + title
        if not link or not re.search(r"[\u4e00-\u9fff]{2,}", title) or "\ufffd" in title:
            continue
        seen.add(link)
        branch = classify(title, kind)
        if not branch or not valid_title(title) or re.search(r"\.\.\.|…", title):
            continue
        day = list_date(a, source_id)
        if day and day > now.astimezone(BEIJING).date().isoformat():
            continue
        row = dict(title=title, url=link, date=day, branch=branch, org=org, source=source_id)
        if kind in ("province", "city"):
            row["region"] = region
            if kind == "city":
                row["city"] = org.removesuffix("科技局").removesuffix("科技创新局")
        elif kind == "lab":
            row["tags"] = region
        rows.setdefault(link, row)
    if not seen:
        raise ValueError("No official detail links found")
    return list(rows.values()), len(seen)


def public_file(session, url):
    # Use the site's public-only transport with independent per-worker sessions.
    opened = monotonic()
    with session.get(url, timeout=(4, 7), allow_redirects=False, stream=True) as response:
        if response.status_code != 200:
            raise ValueError("Public page unavailable")
        buf = bytearray()
        for chunk in response.iter_content(65536):
            buf.extend(chunk)
            if len(buf) > 2400000 or monotonic() - opened > 18:
                raise ValueError("Public response exceeded limits")
    return bytes(buf)


# Preserve time for the other sections in a shared daily job. Never bypass redirects,
# a denied request, TLS checks or a directory that cannot be recognized.
INDEX_TIME_BUDGET = 100


def fetch_index(sid, factory, now, stop_at=None):
    name, region, kind, url, _ = INDEXES[sid]
    state = dict(id=sid, name=name, region=region, kind=kind, url=url, ok=False)
    from requests.exceptions import ReadTimeout
    for attempt in range(2):
        if stop_at is not None and monotonic() >= stop_at:
            break
        try:
            with factory() as session:
                rows, links = parse_index(sid, public_file(session, url), now)
            state.update(ok=True, links=links, count=len(rows))
            return state, rows
        except ReadTimeout:
            if attempt:
                break
        except Exception:
            break
    # Never include remote text, redirects, credentials or exception strings in the public status.
    return state, []


def key_url(url):
    return url.replace("https://service2.most.gov.cn/", MOST)


def links_for(row):
    return {key_url(row["url"]), *(key_url(pair[1]) for pair in row.get("other", [])),
            *(key_url(x["url"]) for x in row.get("schools", {}).values())}


def national_rows(goods, now):
    grouped = {k: [] for k in NATIONAL}
    for article in goods.get("items", []):
        site = article.get("site_id")
        if site not in NATIONAL:
            continue
        title = cleaned(article.get("title"))
        url = article.get("url", "")
        if not valid_title(title) or not allowed_article(site, url):
            continue
        day = ""
        try:
            published = datetime.fromisoformat(article["published_at"].replace("Z", "+00:00"))
            day = published.astimezone(BEIJING).date().isoformat()
            if day > now.astimezone(BEIJING).date().isoformat():
                continue
        except (TypeError, KeyError, ValueError, AttributeError):
            pass
        branch = classify(title, site)
        if not branch or re.search(r"…|\.{3}", title):
            continue
        grouped[site].append(dict(url=url, source=site, title=title, org=article["site_name"],
                                   date=day, branch=branch))
    result = []
    for sid in sorted(NATIONAL):
        src = next((r for r in goods["sources"] if r.get("site_id") == sid), {})
        name = "国家科技管理信息系统" if sid == "grant_most_service" else "国家自然科学基金委员会"
        home = MOST if sid == "grant_most_service" else "https://www.nsfc.gov.cn/p1/3381/2824/zntg.html"
        ok = bool(src.get("ok") and src.get("item_count"))
        if not any(
                x.get("site_id") == sid and allowed_article(sid, x.get("url", ""))
                for x in goods["items"]):
            ok = False
        result.append((dict(id=sid, name=name, url=home, kind="nation", ok=ok,
                            links=int(src.get("item_count") or 0), count=len(grouped[sid])),
                       grouped[sid] if ok else []))
    return result


def allowed_article(sid, url):
    if sid == "grant_most_service":
        return any(safe_source(url, "https://" + host + "/", MOST_PATH) == url and url for host in MOST_HOSTS)
    if sid == "grant_nsfc_guides":
        return bool(url and safe_source(url, "https://www.nsfc.gov.cn/",
                                        r"/p1/3381/2824/\d+\.html") == url)
    if sid not in INDEXES:
        return False
    _, _, _, home, pattern = INDEXES[sid]
    return bool(url and safe_source(url, home, pattern) == url)


# Parse only an unambiguous application interval, never a publication, recommendation,
# consultation, defence or funding period. Other notices stay under “时间待核”.
CN_DAY = r"(20\d\d)年(\d{1,2})月(\d{1,2})日"
CN_CLOCK = r"([012]?\d)(?:[:：]([0-5]\d)|时(?:([0-5]?\d)分)?)"
WINDOW = re.compile(
    r"(?:网上填报(?:项目)?申报书的受理时间|网上填报受理时间|网上集中申报时间|在线申报接收期|网上申报受理时间|网上申报时间)"
    r"(?:为|是)?[:：]?" + CN_DAY + "(?:" + CN_CLOCK + r")?(?:起)?(?:至|到|～|—|~|-)"
    + CN_DAY + "(?:" + CN_CLOCK + r")?(?=截止|[。；;，,]|$)")


def read_interval(content):
    from bs4 import BeautifulSoup
    doc = BeautifulSoup(content.decode("utf-8-sig") if isinstance(content, bytes) else content, "html.parser")
    for tag in doc.select("script,style,nav,footer,aside,noscript"):
        tag.decompose()
    s = re.sub(r"\s+", "", doc.get_text(" ", strip=True))
    if re.search("预申请|延期申报|延长申报|申请意向|征求意见稿|暂停申报|分批次申报", s):
        return {}
    found = set(WINDOW.findall(s))
    if len(found) != 1:
        return {}
    args = found.pop()
    first, last = verified_date(args[:3]), verified_date(args[6:9])
    if not first or not last or not (first <= last):
        return {}

    def clock(values):
        h, minutes, alt = values
        if not h:
            return ""
        return f"{int(h):02d}:{int(minutes or alt or 0):02d}" if int(h) < 24 else None

    t1, t2 = clock(args[3:6]), clock(args[9:])
    if t1 is None or t2 is None or first == last and t2 and t1 >= t2:
        return {}
    return dict(start=first, startTime=t1, due=last, time=t2, what="网上申报",
                steps=[[first + (" " + t1 if t1 else ""), "网上申报开始"],
                       [last + (" " + t2 if t2 else ""), "网上申报截止"]])


LAB_END = re.compile(
    r"(?:开放(?:研究)?(?:课题|基金)(?:项目)?(?:的)?申请(?:书(?:提交)?)?|申请书提交|本年度开放课题受理)"
    r"截止(?:时间|日期|日)(?:为|是)?[:：]?" + CN_DAY + "(?:" + CN_CLOCK + r")?(?=[。；;，,]|$)")


def read_lab_deadline(content):
    """Accept one explicit lab submission deadline. Separate delivery channels require review."""
    from bs4 import BeautifulSoup
    doc = BeautifulSoup(content.decode("utf-8-sig") if isinstance(content, bytes) else content, "html.parser")
    for tag in doc.select("script,style,nav,footer,aside,noscript"):
        tag.decompose()
    text = re.sub(r"\s+", "", doc.get_text(" ", strip=True))
    if re.search("预申请|申报意向|延期|延长|更正|邮戳|送达为准|境外时间|分批|以收到|另行通知", text) or text.count("截止") != 1:
        return {}
    spans = LAB_END.findall(text)
    if len(spans) != 1:
        return {}
    fields = spans[0]
    end = verified_date(fields[:3])
    hour, minute, alt = fields[3:]
    if not end or hour and int(hour) > 23:
        return {}
    hm = f"{int(hour):02d}:{int(minute or alt or 0):02d}" if hour else ""
    return dict(due=end, time=hm, what="开放课题申请",
                steps=[[end + (" " + hm if hm else ""), "开放课题申请截止"]])


def window_for(row, factory):
    if not allowed_article(row["source"], row["url"]):
        return {}
    try:
        with factory() as session:
            content = public_file(session, row["url"])
        data = read_lab_deadline(content) if row["branch"].endswith("lab") else read_interval(content)
        if data and row.get("date") and data["due"] < row["date"]:
            return {}
        return data
    except Exception:
        return {}


def read_guides():
    return json.loads(REVIEWED.read_text(encoding="utf-8"))


def build_index(goods, previous, factory, now, *, results=None, clock_fetch=window_for):
    """Project branch of latest-grants-24h, independent of the news volume and 24-hour cutoff."""
    when = now.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    today = now.astimezone(BEIJING).date()
    issue = read_guides()
    rows = [dict(row, reviewed=issue["reviewed_on"]) for row in issue["items"]]
    verified = {u for r in rows for u in links_for(r)}
    prior = previous.get("calls") or {}
    previous_status = {s["id"]: s for s in prior.get("sources", [])}
    old = {key_url(x["url"]): x for x in prior.get("items", []) if x.get("source")
           and allowed_article(x["source"], x.get("url", ""))
           and classify(x.get("title", ""), INDEXES[x["source"]][2] if x["source"] in INDEXES
                        else x["source"]) == x.get("branch")}
    stop_at = monotonic() + INDEX_TIME_BUDGET
    if results is None:
        # Give the oldest successful read priority if yesterday ran out of time.
        queue = sorted(INDEXES, key=lambda s: previous_status.get(s, {}).get("last_success") or "")
        with ThreadPoolExecutor(max_workers=4) as pool:
            checked = dict(zip(queue, pool.map(lambda s: fetch_index(s, factory, now, stop_at), queue)))
        results = national_rows(goods, now) + [checked[s] for s in INDEXES]
    latest, sources = {}, []
    for raw, found in results:
        source = dict(raw, checked=when)
        sid = source["id"]
        if source["ok"]:
            source["last_success"] = when
        else:
            source["last_success"] = previous_status.get(sid, {}).get("last_success")
        sources.append(source)
        if not source["ok"]:
            continue
        for item in found:
            key = key_url(item["url"])
            if not allowed_article(sid, item["url"]) or key in verified or key in latest:
                continue
            # Old, unreviewed archive pages are not new calls. Keep recent and already indexed records.
            if key not in old and item.get("date") and item["date"] < (today - timedelta(days=35)).isoformat():
                continue
            before = old.get(key, {})
            identity = hashlib.sha256(key.encode()).hexdigest()[:16]
            candidate = dict(item, id="call-" + identity, short=item["title"][:24],
                             seen=when, first=before.get("first", when))
            if before.get("title") == item["title"] and before.get("due"):
                for k in ("start", "startTime", "due", "time", "what", "steps", "window_checked"):
                    if k in before:
                        candidate[k] = before[k]
            latest[key] = candidate

    # At most a few body reads per run, limited to the same allowlisted public sites.
    # Do not silently replace old deadlines when a re-check is unavailable.
    todo = list(latest.values())
    todo.sort(key=lambda x: (old.get(key_url(x["url"]), {}).get("window_attempt", ""), x["url"]))
    todo = todo[:8]
    if todo:
        with ThreadPoolExecutor(max_workers=2) as pool:
            checks = pool.map(lambda x: clock_fetch(x, factory) if monotonic() < stop_at else None, todo)
            for row, span in zip(todo, checks):
                if span is None:
                    continue
                row["window_attempt"] = when
                if span:
                    row.update(span, window_checked=when)
                elif row.get("due"):
                    row["needs_check"] = True
    for u, row in latest.items():
        past = old.get(u, {})
        if "window_attempt" not in row and past.get("window_attempt"):
            row["window_attempt"] = past["window_attempt"]
            if past.get("needs_check"):
                row["needs_check"] = True
    for key, item in old.items():
        if key in verified or key in latest:
            continue
        if not any(s["id"] == item["source"] for s in sources):
            continue
        if item.get("due"):
            if item["due"] < (today - timedelta(days=180)).isoformat():
                continue
        elif (item.get("first") or "")[:10] < (today - timedelta(days=60)).isoformat():
            continue
        latest[key] = item
    # Do not merge generic province notices just because their titles match across regions.
    def dedup_key(x):
        scope = ""
        if x["branch"] == "city":
            scope = (x.get("region", ""), x.get("city") or x["org"])
        elif x["branch"] in {"provfund", "provrd", "provsocial", "special"}:
            scope = x.get("region") or x["org"]
        elif x["branch"].endswith("lab"):
            scope = x["org"]
        return (x["branch"], scope, re.sub(r"\s+", "", unicodedata.normalize("NFKC", x["title"])))

    identities = {dedup_key(x): x for x in rows}
    for item in sorted(latest.values(), key=lambda x: (x["date"], x["url"]), reverse=True):
        # Listings can roll off the first page. If a previously extracted period can no longer
        # be checked for a week, move it out of active counts and calendar until revalidated.
        if item.get("due") and (item.get("window_checked") or "")[:10] < (today - timedelta(days=7)).isoformat():
            item = dict(item, needs_check=True)
        fingerprint = dedup_key(item)
        if fingerprint in identities:
            continue
        identities[fingerprint] = item
        rows.append(item)
    payload = dict(version=1, checked=when, reviewed_on=issue["reviewed_on"], sources=sources, items=rows)
    verify(payload)
    return payload


def verify_schools(row):
    """Only reviewed, dated university notices may set an earlier deadline."""
    def boundary(step):
        day = date.fromisoformat(step["due"])
        time = step.get("time", "")
        if time and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", time):
            raise ValueError("Invalid campus time")
        if not isinstance(step.get("exclusive", False), bool) or (step.get("exclusive") and time):
            raise ValueError("Use an exclusive date or an exact time")
        return day, time or ("00:00" if step.get("exclusive") else "23:59")

    for key, school in row.get("schools", {}).items():
        link = urlsplit(school["url"])
        if (not re.fullmatch(r"[a-z]{2,16}", key) or key == "other" or not school.get("title")
                or not school.get("desc") or link.scheme != "https" or not link.netloc.endswith(".edu.cn")
                or link.username is not None or link.query or link.fragment or not link.path.strip("/")):
            raise ValueError("Invalid campus reference")
        issued = date.fromisoformat(school["date"])
        # A school may publish only an intent or access form. Never create a campus
        # closing date from the system deadline; use it only as an upper bound.
        if not school.get("due") and (not school.get("registration") or school.get("time")
                                      or school.get("exclusive") or not row.get("due")):
            raise ValueError("Missing campus deadline or registration")
        close = boundary(school if school.get("due") else row)
        if close[0] < issued or (row.get("due") and close > boundary(row)):
            raise ValueError("Campus deadline outside the submission period")
        if "registration" in school:
            form = school["registration"]
            if (form.get("kind") not in {"brief", "intent", "access"} or not form.get("desc")
                    or school.get("earlier") or boundary(form)[0] < issued
                    or boundary(form) >= close):
                raise ValueError("Invalid early campus registration")


def verify(payload):
    """Verify editorial rows against the checked-in version and restrict automated rows to official data."""
    if not isinstance(payload, dict) or payload.get("version") != 1:
        raise ValueError("Invalid funding format")
    guides = read_guides()
    reviewed = {r["id"]: dict(r, reviewed=guides["reviewed_on"]) for r in guides["items"]}
    ids, urls = set(), set()
    if not isinstance(payload.get("items"), list) or len(payload["items"]) > 1000:
        raise ValueError("Invalid funding count")
    for x in payload["items"]:
        ref = key_url(x["url"])
        if ref in urls or x["id"] in ids or x.get("branch") not in BRANCHES:
            raise ValueError("Duplicate or unclassified call")
        urls.add(ref)
        ids.add(x["id"])
        if x["id"] in reviewed:
            verify_schools(x)
            if (not x.get("fields") or not set(x["fields"]) <= DISCIPLINES
                    or len(x["fields"]) != len(set(x["fields"]))):
                raise ValueError("Invalid funding disciplines")
            if x != reviewed[x["id"]]:
                raise ValueError("Reviewed funding article changed during collection")
        else:
            sid = x.get("source")
            if (not allowed_article(sid, x["url"]) or not valid_title(x["title"]) or
                    x["id"] != "call-" + hashlib.sha256(ref.encode()).hexdigest()[:16] or
                    not set(x) <= {"id", "branch", "url", "title", "short", "date", "org", "region", "city", "tags",
                                   "source", "seen", "first", "window_checked", "window_attempt", "start",
                                   "startTime", "due", "time", "what", "steps", "needs_check"}):
                raise ValueError("Unexpected funding listing")
            kind = INDEXES[sid][2] if sid in INDEXES else sid
            if classify(x["title"], kind) != x["branch"]:
                raise ValueError("Programme mismatch")
        for key in ("start", "due", "date"):
            if x.get(key):
                date.fromisoformat(x[key])
        if x.get("due") and x.get("start", "") > x["due"]:
            raise ValueError("Funding deadline before opening")
    if not set(reviewed).issubset(ids):
        raise ValueError("Missing reviewed notices")
    source_ids = set()
    for s in payload["sources"]:
        sid = s["id"]
        if sid in source_ids or not isinstance(s.get("ok"), bool):
            raise ValueError("Unexpected funding source status")
        source_ids.add(sid)
        if sid not in INDEXES and sid not in NATIONAL:
            raise ValueError("Unexpected funding source")
        if sid in INDEXES and s["url"] != INDEXES[sid][3]:
            raise ValueError("Unexpected funding index address")
        if sid in NATIONAL and s["url"] not in (MOST, "https://www.nsfc.gov.cn/p1/3381/2824/zntg.html"):
            raise ValueError("Unexpected national source")
    return True
