# Century 网站复原版

原站为 [川嶋あいファンサイト“Century”](https://www.century.st/)。本版根据 2026 年 12 月 13 日保存的原始响应、Internet Archive 和 Common Crawl 快照离线重建。保留日文正文、旧式表格、原有导航和上下分框，补回部分失效入口和图片。原始保存包单独保留。

## 浏览

完全解压 ZIP，在含 `serve.py` 的目录打开终端，运行 `python3 serve.py`。Windows 安装 Python 后可以运行 `py serve.py`。不需安装第三方库，也不需要联网。打开终端打印的首页地址即可。若端口已被占用，运行 `python3 serve.py --port 0`。按 Ctrl+C 停止。

| 路径 | 内容 |
| --- | --- |
| `/` 或 `/index.shtml` | 原站首页。底部菜单切换上方页面 |
| `/2003/` | 一周年首页，按 2003 年 11 月三份索引摘要组装 |
| `/archive.html` | 中文资料目录。支持标题、文件名、快照年份和分类检索 |
| `/forum.html` | 论坛原文检索，支持按年份、版面、编号筛选，点击“同一讨论串”连读 |
| `/forum.html#scope=latest` | 最近补回的讨论正文，默认隐藏疑似广告 |
| `/forum.html#board=early` | 单独阅读「先取りBBS」。可点“同一讨论串”查看多页发言 |
| `/forum.html#scope=ads` | 单列疑似广告，内容和原页仍保留 |
| `/forum.html#scope=compact` | 从页顶短列表补回的 131 个普通主题。支持按新旧标题搜索 |
| `/forum.html#scope=refs` | 38 个仅有间接记录的编号，包括原站管理员转贴的第 4680 号帖 |
| `/forum.html#scope=versions` | 展开对照 5 条帖子在不同日期的正文 |
| `/forum.html#scope=listingAds` | 单列 32 个疑似广告主题的标题 |
| `/forum.html#scope=listing` | 尚缺正文的目录记录，可定位到当时的原始列表 |
| `/archive.html#view=latest` | 第三轮下载的快照，含论坛分页、聊天室和演出菜单 |
| `/archive.html#view=added` | 增补的原始响应，含相同内容的不同日期 |
| `/archive.html#view=verifiedDates` | 借助相同内容和索引摘要补齐的 334 条历史记录 |
| `/archive.html#view=round2` | 第二轮快照，含发言排行、演出记录旧版和宣传图片 |
| `/archive.html#view=pictures` | 历史图片和原尺寸文件 |
| `/bbs/` | 2006 年 5 月 26 日的 aibbs |
| `/bbs/index.cgi?no=1` | 「先取りBBS」原版列表，文件入口为 `public/bbs/sakidori.html` |
| `/bbs2/cf1.cgi` | 2004 年 12 月 5 日的问答板 |
| `/aichat/`、`/chat/` | 房间说明、聊天讲座、历史对话 |
| `/i/index.htm` | 原手机版 |
| `/fc/` | 私设歌迷会的公开页面 |

也可以直接打开 `public/index.html` 和 `public/archive.html`。部分浏览器会限制本地文件的框架导航。随包附带的本机服务还能识别原站的 .shtml 地址和已经保存的部分 CGI 查询地址。只提供 `public/` 中的静态文件，不执行服务器脚本。外站超链接和邮件链接仍会在点击后交给浏览器处理。

### 从首页开始

- 点 AIMANIA → LIVEMANIA，选择左栏年份及场次，可以看到 2002 至 2023 年的演出资料。切换到 GOODSMANIA 可浏览周边和票根。
- 点 BBS → ☆aibbs☆ 查看主留言板。点 ☆先取りBBS☆ 查看演出及新碟讨论，标题旁的「保存分を読む」可打开合并后的讨论串。点 ☆Q&A掲示板☆ 可进入问答板，选择「ツバサニュース」可直接跳到原话题。
- 点 CHAT，左侧「2004年のチャット記録」链接可打开旧对话。此处只供阅读，无法登录、入室、发帖或提交申请。

## 增补资料

论坛正文和仅存目录的记录分开计数。支持输入 `#5760` 这样的原帖编号。如果没有独立正文，搜索框下方会提示可用的目录或编号线索。标题右侧的回复数沿用当时页面的记录，部分回复未留存。用 `#13643` 可以对照一条主题在 2005 和 2006 年的标题。「先取りBBS」保留了原始分页，省略分页的主题链接可转到讨论串。只剩目录的旧地址会打开对应记录，显示其原始出处。主论坛的「発言ランク」入口可查阅当年的公开排行。2003 年 12 月 23 日演出页保留现站版和 2004 年初的旧版，页首可以切换。

历史目录注明直接取回、同内容复用和本地还原的记录。部分 GIF 分别提供回放原件和校验通过的副本。两张 Flash 宣传图仅展示内嵌 JPEG。快照日期为 UTC，发帖时间沿用原站显示。详情见本包 `rebuild-tools/RECOVERY.md` 或仓库根目录的 `RECOVERY.md`。增补的 ARC、WARC 与索引在 `rebuild-tools/supplement/`，基线归档未改动。

## 复原依据

- 原站镜像和原始 WARC 保存在单独的 `Century-preservation.zip`。其文件未被本次重建覆盖。网站文件与原始资料分开，回放日期和图片替代信息可查 `sources.json`，旧地址映射可查 `routes.json`。
- 首页、ABOUT、AIMANIA、DISCOGRAPHY、歌迷会首页和 2023 年 9 月 9 日演出页的 1280×960 基准首屏均与保存时的现站截图一致。手机版只补回原地址的 120×60 宣传图。像素结果受字体、浏览器和动画时机影响。
- 原站问答板入口 cf1.cgi 失效，改接同一问答板的 cf.cgi 快照。用原话题编号及标题核对 20 份目录快照，在 377 个位置接回 104 个主题的存档记录。部分记录保留了原站的删除标记，仍有未保存的发言或分页。
- 聊天室恢复了分框、菜单、注意事项、《CHAT講座》和房间列表。「カワシマニア」和「雑談」只留下入室加载页。2004 年的旧对话另有入口。
- 站方介绍中一张开站公告原图缺失，用同页相同尺寸、同日公告图补位。旧 FAQ、花篮照片、留言板图标和部分宣传图有同址快照。未找到另一张留言板装饰图 g2.gif。
- 「僕たちは...」原页面为空，本版明确标注并链接到原唱片曲目。RADIOMANIA 的旧菜单缺失，按现存年份列出了 2003 至 2009 年的原文。需要认证的页面保留提示，未访问会员区。
- 计数器保留采集时的数值。本版不模拟用户活动，未重建后台数据库。请尊重版权和历史发言人的隐私，仅在本地查阅。

## 从归档再次构建

普通浏览无需执行以下步骤。准备一份完整保存包的解压副本，把本包 `rebuild-tools/` 下的文件复制到该副本的根目录，保留原有 `archive/`、`evidence/` 和构建脚本。使用 Python 3.11 或更高版本，在副本目录执行以下命令。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python rebuild_web.py website
python3 website/serve.py
```

重建时会验证 `original.sha256`、`supplement.sha256` 和 ARC、WARC 中每条响应的 SHA-256，并要求输出目录尚不存在。依赖就绪后，构建过程无需联网。浏览器测试可用 `.venv/bin/python -m unittest -v`，需安装 Chromium 与日文字体。
