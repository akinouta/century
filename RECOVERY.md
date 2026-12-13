# Century 历史资料增补

2026 年 12 月 13 日整理。基线为 [v0](https://github.com/akinouta/century/tree/v0)，提交 `0a5084bc9bce1b9925d685d47c4a64993b843917`。本分支的增补资料保存在 `supplement/`，未改写 `archive/`、`site/`、原有截图或 `original.sha256`。

## 怎么看

运行 `python3 website/serve.py`，在服务地址打开以下路径。也可浏览 `website/public/` 下的静态页面。站内表单仅供查看。

| 路径 | 内容 |
| --- | --- |
| [dictionary.html](website/public/dictionary.html) | 「川嶋あい辞典」检索页，支持日文词名、读音、正文及编号 |
| [2004/dic/](website/public/2004/dic/index.html) | 原版左右分框，左侧点「全表示」后选择词条 |
| [forum.html#scope=topics](website/public/forum.html#scope=topics) | 讨论串目录和有日期的标题、回复数 |
| [bbs/sakidori.html](website/public/bbs/sakidori.html) | 「先取りBBS」原版入口，选择「保存分を読む」连读发言 |
| [forum.html#board=early](website/public/forum.html#board=early) | 单独检索「先取りBBS」，同号帖子与 aibbs 分开 |
| [aichat/index.html](website/public/aichat/index.html) | 聊天室与《CHAT講座》，仅供阅读 |
| [archive.html#view=verifiedDates](website/public/archive.html#view=verifiedDates) | 按档案索引核验后补齐的日期和地址 |
| [archive.html#view=round2](website/public/archive.html#view=round2) | 第二轮的快照、演出旧版与宣传图 |
| [forum.html#scope=latest](website/public/forum.html#scope=latest) | 第三轮首次收录的发言 |
| [forum.html#scope=compact](website/public/forum.html#scope=compact) | 第四轮增补的主题标题、回复数及原始出处 |
| [forum.html#scope=refs](website/public/forum.html#scope=refs) | 仅有转贴、删除公告、提及、手机版导航或引用网址的编号 |
| [forum.html#scope=versions](website/public/forum.html#scope=versions) | 同一帖子的不同正文及快照 |
| [forum.html#scope=listing](website/public/forum.html#scope=listing) | 仅存目录，点“原目录”可定位到原页 |
| [archive.html#view=latest](website/public/archive.html#view=latest) | 第六轮直接取回的论坛引用页和公益横幅 |
| [archive.html#view=linked](website/public/archive.html#view=linked) | 从当年的引用网址取回的 6 张图片 |
| [archive.html#view=round5](website/public/archive.html#view=round5) | 第五轮直接取回的快照 |
| [forum.html#board=ai&q=%238159](website/public/forum.html#board=ai&q=%238159) | 对照第 8159 号帖的历次原页 |
| [archive.html#view=common](website/public/archive.html#view=common) | 第三轮 Common Crawl 记录、论坛分页及演出菜单 |
| [archive.html#view=past&q=mode%3Dran](website/public/archive.html#view=past&q=mode%3Dran) | 2004 至 2005 年的「発言ランク」 |
| [forum.html#scope=new](website/public/forum.html#scope=new) | 历次增补的帖子。可输入日文关键词、昵称或 `#编号` |
| [forum.html#board=ai&topic=1](website/public/forum.html#board=ai&topic=1) | 2003 年 11 月 10 日「新BBSです」和 12 条回复 |
| [archive.html#view=added](website/public/archive.html#view=added) | 各轮直接取回的页面和文件 |
| [archive.html#view=pictures](website/public/archive.html#view=pictures) | 历史图片，点缩略图打开原尺寸文件 |
| [archive.html#view=past](website/public/archive.html#view=past) | 全部历史条目，含相同内容的多个日期与核验通过的本地还原页 |

## 第六轮增补

本轮从[第五轮保存点](https://github.com/akinouta/century/tree/80cb4c3fdd506e41004b007856ca077758107568)继续。互联网档案馆索引里待查的 **1,009 份论坛引用页**全部取回。沿旧站链接另取回 **6 张图片**，其中一张另有一份 2020 年的互联网档案馆快照。

### 现有索引的核对结果

| 来源 | 本地已核对 | 范围 |
| --- | ---: | --- |
| Internet Archive | 6,063 条日期和网址记录 | 合并的公开索引涉及 4,738 种内容摘要，全部可核对 |
| Common Crawl | 2,366 条记录 | 从 130 批已检查的索引中筛选，逐条核对原始 ARC 或 WARC |
| 历史目录合计 | **8,429 条** | 分开保留不同日期和网址，不同来源可能包含同一页面 |

互联网档案馆的 4,738 种摘要中，4,260 种来自已保存的原始数据，462 种为整页摘要核验通过的问答板还原页，16 种为补回末尾换行字节后通过核验的 GIF。WARC 仅收录实际下载的响应，另用清单记录复用和本地还原的依据。各项统计见[重建报告](website/recovery.json)，[待匹配清单](website/unmatched.json)已清空。以上范围限于查到的公开索引。未被抓取的内容、会员资料及服务器数据库不在其中。

### 图片和版式

- [「あすかちん」第 25 号词条](website/public/dictionary.html#q=%2325)的两条相关链接指向[あいちゃん](website/public/img/aichan_asu0302.gif)和[カメハメハ大王](website/public/img/asuka_kamehameha.jpg)。原词条来自 2004 年 12 月 30 日。两幅作品由原站现在仍可访问的公开文件补回。
- [2004 年 12 月 5 日聊天室维护页](website/public/_history/20041205043720-9355f6b7651c.html)重新显示了三张蓝字对话图。这三张图和辞典两幅作品的服务器 Last-Modified 均为 2003 年 9 月 26 日。档案馆没有这五个文件的可核对摘要，不能据服务器日期断定文件从未改动。
- [川嶋あい公益横幅](website/public/_history/20201021231320-8a02dbdb47cb.jpg)接回了 515 份论坛页面。[2020 年存档索引](supplement/round6.cdx.json)中的摘要与下载结果一致，现站下载的版本与存档逐字节相同。另将 12 份早期手机页面的「戻」接到存留的 `i/index.htm`。原链接 `i/index.html` 的三份历史记录均为 404。
- [图片响应清单](supplement/linked-images.json)和[独立 WARC](supplement/linked-images.warc.gz)保留 6 份图片响应、1 次域名跳转及 2 份原站 404。各图片的原始引用页可以从[补回图片](website/public/archive.html#view=linked)打开。所有展示副本本地加载。

### 论坛和检索

- 新取回的 1,009 份论坛页面中，496 份包含帖子，513 份只剩空白表单。逐条核对了 496 段预填的引用文字，去掉引用前缀、统一空白后，全部与已存的相应帖子吻合。本轮未出现新的独立正文。
- [历次原页示例](website/public/forum.html#board=ai&q=%238159)列出实际刊登同一编号正文的快照。共从 2,829 份原页定位到 30,994 处发言，4,076 条发言出现在多份原页中，3,676 条出现在多个 UTC 日期。统计排除了推导页和复用页。按版面及编号去重，仍有 **6,974 条正文**，默认展示 6,659 条，其余 315 条为疑似广告。
- 在 1,142 份缺正文的回复表单上附了有关讨论或目录的链接。其中 895 份可根据主题和引用编号定位到另存的对应正文。例如[2004 年 5 月 20 日的表单](website/public/_history/20040520062839-9bcd2de81b9a.html)可打开[第 5672 号帖](website/public/forum.html#board=ai&q=%235672)。原始响应和阅读版分开保存。
- 共补接 3,136 处旧版导航，包括停用的列表入口、帮助、搜索、发言排行及手机版上一条、下一条。丢失的分段链接在能核实首帖时指向同串已存正文，保留原有区间标签并在链接提示中说明。
- 2004 年 6 月 2 日的两个引用网址分别含 [#5394](website/public/forum.html#scope=refs&q=%235394) 和 [#5411](website/public/forum.html#scope=refs&q=%235411)，主题均为 [#5392「１年前」](website/public/forum.html#scope=listing&q=%235392)。两份表单均为空，不据网址推定其作者或发言内容。现有 40 个间接编号和 444 条仅存目录的记录，其中普通目录 412 条。
- 从旧版菜单和手机页另提取了涉及 271 个编号的 328 个未收录链接。[逐项查询结果](supplement/forum-availability.json)保留初查与 25 次复查。档案馆的可用性接口曾对其中 13 个地址返回超时，均已得到无错误的最终响应，未返回可用快照。另保存了[图片、缺页和词条的索引查询](supplement/link-checks.json)。

[第六轮 WARC](supplement/round6.warc.gz)和[对应清单](supplement/round6.json)含 1,010 份原始回放响应。全数核过回放时间和完整内容摘要。部分链接按默认端口、站点域名别名或原始参数的索引顺序请求。清单中 `url` 保留索引网址，`requested_url` 记录实际请求。

## 第五轮增补

与[第四轮提交 e8b1199](https://github.com/akinouta/century/tree/e8b1199b28377729163e07b129a5bc8ea2332377)对照，新增 **787 份原始响应**。另有 215 个日期或地址可由已存内容和档案馆的整页摘要独立核对。历史目录由 6,417 条增至 **7,419 条**。

### 辞典

- 恢复了 [2004 年日文分框入口](website/public/2004/dic/index.html)、注意事项、背景图、样式表及按读音、分类和更新时间排列的目录。[一周年首页](website/public/2003/index.html)底部的 DICTIONARY 也已接回 2004 年的快照。入口、目录、词条和图片跨越不同日期，未假定它们曾在同一天同时显示。
- 站方[更新记录](website/public/pastinfo.htm)记载辞典自 2007 年 4 月 27 日起转为会员专用。这里只收录此前公开的资料。431 份辞典快照最早为 2004 年 6 月 15 日，最晚为 2007 年 1 月 27 日，涉及 234 种不同内容。现站会员入口仍显示访问提示。
- 原目录中找到 **205 个词名**。索引中有可核对正文的 **204 个词条**均已取回，共 212 个版本。8 个词条各有两版，包括[餃子の歌](website/public/dictionary.html#q=%234)和[ハチ公](website/public/dictionary.html#q=%2355)。[第 213 号「あいす」](website/public/dictionary.html#q=%23213)只留有目录，原分类为「人物」，原页标注的更新时间为 2005 年 1 月 13 日 20:52。按原网址查询至 2007 年 4 月 26 日的 CDX，没有返回该页。另有 28 个词条在目录中留下不同的更新记录。
- [dictionary.json](website/dictionary.json)记录词条、版本、原目录、日期和文件。阅读版依据原始分框的声明用 EUC-JP 显示。旧程序曾在多字节字符中间插入关键词链接。阅读副本移除 6 处错位的链接标签并保留所有文字字节，例如[第 20 号](website/public/dictionary.html#q=%2320)。其余有效词条链接继续指向本地原页。未存的分类分页有 150 处链接可按原文小节标题接到最接近的完整目录。

### 论坛

- [讨论串目录](website/public/forum.html#scope=topics)列出默认展示的 648 个有首帖的讨论串。610 个有原目录，174 个有不止一种标题或回复数。例见[第 8159 号「AIMANIA更新」](website/public/forum.html#scope=topics&q=%238159)。此串共保存 200 条发言，含首帖。原站目录最后一次标有 313 条回复。原站的记录与本地实际收录数量分开显示。
- 在[原始菜单记录](website/forum-menus.json)里补齐 4 个曾被截断的完整标题，包括[第 17012 号](website/public/forum.html#scope=listing&q=%2317012)。保留简称和原来的回复数。接回 2,482 处失效的菜单链接，给 1,143 个此前没有落点的主板、手机版和问答板旧网址补上导航。已能回放的实际页面优先保留。
- 取回了此前只会跳至 12 月版本的 [2004 年 10 月 17 日分页](website/public/archive.html#view=round5&q=20041017204345)，核对出 37 条已有发言。该批共 505 份主论坛分页和引用页，其他记录含搜索、问答、旧表单、聊天室颜色页和辞典。新增的论坛页面没有带来新的独立正文，默认展示的帖子仍为 6,659 条。

### 原始文件与校验

[round5.cdx.json](supplement/round5.cdx.json)保存 220 条新索引，其中辞典 212 条、入会申请表 6 条、聊天颜色页 2 条。来自 Internet Archive CDX 对 Century 公开网址的查询和截止到 2007 年 4 月 26 日的辞典查询。按完整地址和时间排除既有记录。原始响应保存在 [round5.warc.gz](supplement/round5.warc.gz)，对应[逐项清单](supplement/round5.json)。

787 份响应逐条验证回放日期与 SHA-256。786 份的原始字节与索引 SHA-1 直接吻合。另 1 份为辞典背景图，原回放文件 925 字节，追加一个换行字节后的副本通过原索引校验。二者分别保留。共 4,737 种已知的索引摘要中，3,728 种可核对，尚缺的 1,009 种均为主论坛引用页。引用页可能重复包含多条已存发言或只显示表单，缺少的摘要数不能用来推算遗失帖子数。

## 第四轮增补

本轮重新读取[第三轮保存的原件](https://github.com/akinouta/century/tree/3009e263a87b759a3faf1eaa4d7e4234951cc06b)。新辨认出的目录和间接记录与独立正文分开统计。默认展示的正文仍有 **6,659 条**，含疑似广告合计 6,974 条。历史目录仍有 6,417 条快照。

- 从 aibbs 页顶的短列表中找到 311 处记录，按版面和编号去重，新增 **131 个普通主题**及 [32 个疑似广告主题](website/public/forum.html#scope=listingAds)。普通主题的快照从 2003 年 11 月到 2008 年 2 月。全站仅有目录的记录由 281 条增至 444 条，默认显示 412 条。标题和回复数取自同一份原始记录，日期为抓取时间。
- 14 个普通主题有多种标题或回复数。例如[第 13643 号](website/public/forum.html#scope=compact&q=%2313643)从 2005 年的「Miスレッド」和 11 条回复，变为 2006 年的「Ｍｉ（エムアイ）スレッド」和 121 条回复。另有[第 12014 号「１０００回目ライブ」](website/public/forum.html#scope=compact&q=%2312014)，原页标有 49 条回复。这些数字只说明当时目录的记载。
- 另存 **38 个编号**的原文依据。其中[第 4680 号](website/public/forum.html#scope=refs&q=%234680)由管理员转贴在第 4685 号中，可读原发帖时间、署名和转贴文字。其余 20 个见原站删除公告，4 个由其他发言提及，13 个只出现在手机版导航中。没有根据编号空缺推算帖子。
- 比较有完整时间的桌面版快照，保留 **5 条帖子**各自较早的正文和出处。例如[第 11689 号](website/public/forum.html#scope=versions&q=%2311689)关于采访日期的文字从「来週」改为「4月8日」。每个帖子仅计一次。原页中的失效短列表和手机版导航链接可返回对应记录。
- [forum-evidence.json](website/forum-evidence.json) 可核对短列表每次出现的位置、编号线索和较早的正文。对 126 个原页中有独立链接且未收录到索引的普通主题，按当时页面的日期查询 Internet Archive 的 [Wayback Availability API](https://archive.org/wayback/available)。[逐条查询记录](supplement/compact-availability.json)中有两个主题首次查询超时。连同第三轮「先取りBBS」查询中的两次超时，四次重查都获得正常响应，原请求和重查结果分别保留。两批共 145 个网址均未返回可用快照。其他地址和分页仍可能有副本。互联网档案馆的回放接口仍返回 HTTP 503，尚缺的 1,776 种摘要继续保留在[待取回清单](website/unmatched.json)中。

## 第三轮增补

与[第二轮提交 658c13f](https://github.com/akinouta/century/tree/658c13f9f7f1733ab4e857cc5b1331f48ed35574)对照，本轮从 [Common Crawl](https://commoncrawl.org/) 的公开抓取中找回了「先取りBBS」和聊天室的多个原版页面。没有更改两轮既有的 WARC 和对应索引。

### 论坛和聊天室

- 「先取りBBS」原站参数为 `no=1`。共找回 400 条有正文的帖子，其中 396 条默认展示，分属 27 个主题，发言从 2005 年 4 月 18 日到 2010 年 8 月 25 日。可以连读[「サンキュー！」巡演](website/public/forum.html#board=early&topic=392)的 72 条、[「On The Street」](website/public/forum.html#board=early&topic=24)的 62 条和[2009 巡演](website/public/forum.html#board=early&topic=1218)的 21 条发言。每条都可以定位到实际收录的原页。
- 全站有 **6,659 条**默认展示的正文，另有 **315 条**[疑似广告](website/public/forum.html#scope=ads)。在原件与浏览版中都保留。按板块和帖子编号去重后合计 6,974 条，其中 711 条在第三轮首次取得。疑似广告包括 2017 至 2018 年主论坛含推销关键词或外链的 311 条以及另一个版面核过内容的 4 条。分类可能有误。浏览副本停用了本轮新增的旧论坛页内站外跳转。
- **281 条**仍只有目录，其中主论坛 256 条、问答板 6 条、「先取りBBS」19 条。后者包含「松山ツアー」「福岡のライブ」等[仅存目录的主题](website/public/forum.html#board=early&scope=listing)。这 19 个主题在当时的目录中合计标有 114 条回复。逐一向 Internet Archive 查询[原始链接与保存日期](supplement/early-availability.json)，均未返回可用快照。查询结果仅涉及这些网址，其他分页仍有可能留下副本。打开旧链接时会转到相应目录，尚未取得的正文没有根据标题补写。
- 聊天室接回「ルーム説明」「CHAT講座」「カワシマニア」「雑談」。两个房间的入口页仅留有加载提示，复原站不会尝试连接旧服务。原有的[2004 年聊天记录](website/public/chat/index.html)继续单列。

### 来源与核验

本轮检索 Common Crawl 公布的 130 个索引批次，88 个批次含符合条件的记录。筛出的 **2,366 条**公开记录已全部逐条取回并核对，时间跨度为 2010 年 2 月 9 日至 2026 年 9 月 16 日。包含 2,355 份 HTML、8 份同一圣诞演出 PDF 和 3 份 GIF。PDF 和 GIF 的内容均已有副本。按完整内容摘要去重，共有 1,561 种内容，其中 1,299 种字节序列此前未在本项目的归档和核验结果中出现。动态计数和表单也会改变摘要。全站历史目录现有 6,417 条记录。

本轮取得了 3 条 ARC 和 2,363 条 WARC 记录。17 条 WARC 的 HTTP 正文开头带有一组额外的回车换行。先验证 WARC 中整个数据块的摘要，再验证除去这两字节后的正文与 CDX 和 WARC 标注的正文摘要一致。清单在这些记录上标有 `payload_skip`。所有原始压缩数据保持原样。

- [common-crawl.records.gz](supplement/common-crawl.records.gz) 逐条拼接原始压缩数据段。[common-crawl.json](supplement/common-crawl.json) 给出原网址、抓取时刻、抓取批次、远端文件和字节范围、本地偏移、CDX SHA-1、原记录及正文的 SHA-256。可从 `https://data.commoncrawl.org/` 加上 `filename`，按 `offset` 到 `offset + length - 1` 取回同一数据段。
- [common-crawl-coverage.json](supplement/common-crawl-coverage.json) 记录各批次索引来源、筛选数、已校验数和未取回的条目。10 批使用公开 CDX 查询接口，120 批在公开的 `cluster.idx` 和压缩 CDX 分块内查找。仅选择 `century.st` 及 `www.century.st` 公开阅读范围的 HTTP 200 记录。筛选排除登录、会员、编辑、删除及管理页面。
- 另外补齐了 **334 条**此前未展开的 Internet Archive 日期或地址，133 条复用同板块或同首页的相同字节，146 条复用已核验的引用页，55 条为已核验的 GIF。每个目标都有独立的 CDX 记录，完整字节必须匹配目标 SHA-1。来源见 [verified-dates.json](website/verified-dates.json)。这些条目不计作新下载。本轮问答板目录可定位到 104 个主题，共 377 处链接。
- [public-pages.cdx.json](supplement/public-pages.cdx.json) 收录 277 条新增的互联网档案馆索引记录，涉及 262 种摘要。其中有 204 个 2004 年至 2005 年间的公开词条阅读地址。依据站方[更新记录](website/public/pastinfo.htm)，辞典从 2007 年 4 月 27 日起转为会员专用，只选择这一日期之前的公开存档。
- 本轮互联网档案馆的索引和回放接口多次返回 HTTP 503。原索引中仍有 1,514 种摘要未取得，新增线索的 262 种也未取回，合计 1,776 种。上述词条只有地址和摘要，未计为恢复的页面。没有用相似内容代替。

## 第二轮增补

以[首轮提交 e8c4b25](https://github.com/akinouta/century/tree/e8c4b25ad39a0b52758e292cffa6fc3e152a6210)为对照。本轮保存 **624 份**来自 Internet Archive 的独立回放响应，逐份核对了抓取时间与整份内容的 CDX SHA-1。主论坛电脑版 540 份，手机版 18 份，问答板 63 份，另有演出记录、首页框架和 Flash 宣传图各一份。论坛页内含 7 份电脑版和 2 份手机版的公开发言排行。快照中也有空白回复表单和重复内容。

| 项目 | 首轮结束 | 本轮结束 |
| --- | ---: | ---: |
| 直接取回的增补响应数 | 947 | 1,571 |
| 论坛正文，按版面和编号去重 | 6,225 | 6,263 |
| 其中 aibbs | 5,777 | 5,815 |
| 其中问答板 | 448 | 448 |
| 未匹配的原始索引摘要 | 2,144 | 1,514 |

- 新增 **38 条**正文，分布在 7 个主题中。其中有[「時雨の…」](website/public/forum.html#board=ai&topic=4021) 12 条、[「合格しました☆」](website/public/forum.html#board=ai&topic=11144) 10 条、[「約束の日」](website/public/forum.html#board=ai&topic=6459) 9 条。也找回了[第 5760 号回复](website/public/forum.html#board=ai&q=%235760)。点击“原页快照”可查看当时的分页。
- 另外整理出 **262 条仅存目录的记录**，包括 252 个主题和 10 条回复。每条都链接到原列表。时间不补年份，问答板保留当时的最后更新时间。原目录截断的标题保留可读字符和省略号。这些记录未计入正文数。
- [2003 年 12 月 23 日演出旧版](website/public/_history/20040201045731-d702636bd26e.html)来自 2004 年 2 月 1 日的快照。首曲版本、安可标注等与[现站保存版](website/public/l031223.htm)有差异，两版可互相切换。
- [两版宣传图](website/public/archive.html#view=pictures&q=250x250.swf)使用同一旧网址，分别宣传「サンキュー！」和「大切な約束／もう1つの約束」。浏览版只提取 Flash 文件中的 250×250 JPEG，不执行插件或模拟动画。第一版 SWF 原件在第二轮 WARC，另一版在基线 WARC。
- 首轮补回的首页正文、更新记录、简介、唱片资料、讨论串、手机版和聊天室记录继续保留。两轮共新增 793 条帖子。部分楼层仍有跳号，手机版独有的发言可能只留下开头。删除说明按原文保留。

## 早期资料与核对方式

| 文件 | 用途 |
| --- | --- |
| [supplement/round2.warc.gz](supplement/round2.warc.gz)、[round2.json](supplement/round2.json) | 第二轮原始响应和索引。含有 Content-Encoding 的记录保留压缩原件和解码后的校验信息 |
| [rankings.cdx.json](supplement/rankings.cdx.json) | 从公开论坛 CDX 中单独筛出的 9 条发言排行记录，限定为原菜单里的 `mode=ran&no=0` |
| [supplement/additional.warc.gz](supplement/additional.warc.gz)、[additional.json](supplement/additional.json) | 首轮取回的 HTTP 200 响应。每条记录含原地址、回放地址、采集时间、长度、WARC 偏移及校验值。保留正文和选定响应头 |
| [live-assets.json](supplement/live-assets.json)、[images.cdx.json](supplement/images.cdx.json)、[availability.json](supplement/availability.json) | 非动态页面的 CDX 补充索引、全域图片索引、20 个指定地址的可用性查询记录。存在索引或时间戳不代表已下载 |
| [website/recovery.json](website/recovery.json) | 重建时计算的统计 |
| [website/identical-sources.json](website/identical-sources.json) | 同地址、同内容，不同抓取日期的来源映射。比较时规范化站点别名、默认端口和参数顺序 |
| [website/quotation-sources.json](website/quotation-sources.json) | 本地还原的问答板引用页，列出输入快照、整页 CDX 摘要和 SHA-256 |
| [website/unmatched.json](website/unmatched.json) | 尚未匹配的内容摘要及候选回放地址。仅存于管理目录，静态服务不对外提供此文件 |

查询 Internet Archive 的 [CDX API](https://web.archive.org/cdx/search/cdx) 时，使用 `www.century.st/*` 并筛选成功的静态响应，排除带查询参数、认证范围和 CGI、PHP 的地址。图片另按 `century.st`、`matchType=domain` 和 `mimetype:image/.*` 查询。仅处理公开内容。目录合并原始索引、补充静态索引和发言排行索引。图片索引作交叉核验，其中的受限目录未抓取。原有索引中的少量站外素材仅限原站引用的具体网址。

回放使用 Internet Archive 的 `id_/` 接口。索引主键保留 CDX 地址，使用旧站域名别名或省略默认端口时把实际地址记在 `requested_url`。构建时比对 Memento 时间、回放地址和摘要，按 WARC 偏移和 SHA-256 核验每条响应。

两轮增补的 1,571 份响应中，1,552 份原始字节直接符合 CDX。首轮的 18 份 GIF 和一份 HTML 在原始清单中的差异保持原样。本次已查清这些差异。

- 15 种 GIF 涉及基线与首轮共 23 份回放。每份末尾追加一个换行字节 `0a` 即与相应 CDX 摘要完全一致。保留回放原件，另生成 15 个可解码副本，目录中标为“已核验 GIF”。来源及两个版本的校验依据见 `recovery.json` 中的 `verified_gifs` 和原始清单。
- 2025 年 2 月 24 日的首页框架取回了 629 字节的 gzip 原件，压缩数据的 SHA-1 符合档案索引。解压后的 1,059 字节与首轮 2024 年 4 月 30 日的原始回放完全相同。
- 第二轮结束时历史目录共 3,717 条，含基线 827 条、增补 1,571 条、同址同内容复用 857 条，以及本地核验还原的 462 条问答板引用页。引用页沿用同主题的原文，仅调整展示顺序、版式和引用框，整份文件校验通过才输出。本地还原和同内容复用均不作为新响应写入 WARC。
- 第二轮合并索引后共 4,455 种摘要，原始响应匹配 2,464 种，本地核验还原 477 种。尚未匹配的 **1,514 种**均来自主论坛 `bbs/index.cgi`，其中 1,513 种对应带引用参数 `IN` 的地址。这些地址引用的 1,247 个不同发言编号均有本地正文，页面中还可能有其他发言。剩下的一个普通分页是 2004 年 10 月 17 日的 `?no=0&page=5`，回放会跳到同年 12 月 20 日，两份索引摘要不同，未用后者替代。不同的引用、分页和空回复表单均可能产生独立摘要，无法由此推算缺失帖子数。

## 仍可补充的资料

最有用的是仅存目录的讨论串原文、公开时期的辞典第 213 号「あいす」另存页、`bbs/g2.gif`、`img/bbs_20021121_02a.gif`、`radiomenu.htm` 及 `s01304.htm`。有日期和原网址的截图也可以帮助核对版式。请勿提供密码、Cookie、私信或会员区资料。

## 重建和继续采集

在仓库根目录执行，使用 Python 3.11 以上版本。首次使用时先在虚拟环境安装 `requirements.txt`。离线构建只使用本地资料，输出目录需要是新目录。

```sh
sha256sum --check --quiet original.sha256
sha256sum --check --quiet supplement.sha256
python3 rebuild_web.py rebuilt
python3 rebuilt/serve.py
python3 rebuild_web.py --v0 baseline
```

本轮结束时待匹配清单为空，直接运行下面的续抓命令会显示 0 项。如日后发现新的公开索引，可在审核和合并索引后小批量续抓。工具按索引选择未匹配的公开地址，限制频率，遇到限流或网关错误停止，重跑会跳过已保存的响应。

```sh
python3 resume_wayback.py /tmp/century-next --limit 20
python3 wayback.py /tmp/century-next /tmp/century-import --label round6
```

有校验通过的新响应时再执行第二条命令，将采集结果写入新目录。该示例只生成独立的待核验文件。新增资料应另建批次，保留本轮和此前的原件、清单与摘要。测试命令为 `python3 -m unittest -v`，浏览器测试还需要 Chromium 和日文字体。
