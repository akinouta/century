# Century 历史资料增补

2026 年 12 月 13 日整理。基线为 [v0](https://github.com/akinouta/century/tree/v0)，提交 `0a5084bc9bce1b9925d685d47c4a64993b843917`。本分支的增补资料保存在 `supplement/`，未改写 `archive/`、`site/`、原有截图或 `original.sha256`。

## 怎么看

运行 `python3 website/serve.py`，在服务地址打开以下路径。也可浏览 `website/public/` 下的静态页面。站内表单仅供查看。

| 路径 | 内容 |
| --- | --- |
| [bbs/sakidori.html](website/public/bbs/sakidori.html) | 「先取りBBS」原版入口，选择「保存分を読む」连读发言 |
| [forum.html#board=early](website/public/forum.html#board=early) | 单独检索「先取りBBS」，同号帖子与 aibbs 分开 |
| [aichat/index.html](website/public/aichat/index.html) | 聊天室与《CHAT講座》，仅供阅读 |
| [archive.html#view=verifiedDates](website/public/archive.html#view=verifiedDates) | 按档案索引核验后补齐的日期和地址 |
| [archive.html#view=round2](website/public/archive.html#view=round2) | 第二轮的快照、演出旧版与宣传图 |
| [forum.html#scope=latest](website/public/forum.html#scope=latest) | 第三轮首次收录的发言 |
| [forum.html#scope=compact](website/public/forum.html#scope=compact) | 第四轮增补的主题标题、回复数及原始出处 |
| [forum.html#scope=refs](website/public/forum.html#scope=refs) | 仅有转贴、删除公告、提及或手机版导航的编号 |
| [forum.html#scope=versions](website/public/forum.html#scope=versions) | 同一帖子的不同正文及快照 |
| [forum.html#scope=listing](website/public/forum.html#scope=listing) | 仅存目录，点“原目录”可定位到原页 |
| [archive.html#view=latest](website/public/archive.html#view=latest) | 第三轮抓取记录、论坛分页及演出菜单 |
| [archive.html#view=past&q=mode%3Dran](website/public/archive.html#view=past&q=mode%3Dran) | 2004 至 2005 年的「発言ランク」 |
| [forum.html#scope=new](website/public/forum.html#scope=new) | 历次增补的帖子。可输入日文关键词、昵称或 `#编号` |
| [forum.html#board=ai&topic=1](website/public/forum.html#board=ai&topic=1) | 2003 年 11 月 10 日「新BBSです」和 12 条回复 |
| [archive.html#view=added](website/public/archive.html#view=added) | 各轮直接取回的页面和文件 |
| [archive.html#view=pictures](website/public/archive.html#view=pictures) | 历史图片，点缩略图打开原尺寸文件 |
| [archive.html#view=past](website/public/archive.html#view=past) | 全部历史条目，含相同内容的多个日期与核验通过的本地还原页 |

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

最有用的是仅存目录的讨论串原文、当年公开的辞典另存页、`bbs/g2.gif`、`img/bbs_20021121_02a.gif`、`radiomenu.htm` 及 `s01304.htm`。有日期和原网址的截图也可以帮助核对版式。请勿提供密码、Cookie、私信或会员区资料。

## 重建和继续采集

在仓库根目录执行，使用 Python 3.11 以上版本。首次使用时先在虚拟环境安装 `requirements.txt`。离线构建只使用本地资料，输出目录需要是新目录。

```sh
sha256sum --check --quiet original.sha256
sha256sum --check --quiet supplement.sha256
python3 rebuild_web.py rebuilt
python3 rebuilt/serve.py
python3 rebuild_web.py --v0 baseline
```

如需进一步补档，可小批量续抓。工具按索引选择未匹配的公开地址，限制频率，遇到限流或网关错误停止，重跑会跳过已保存的响应。

```sh
python3 resume_wayback.py /tmp/century-next --limit 20
python3 wayback.py /tmp/century-next /tmp/century-import --label round3
```

有校验通过的新响应时再执行第二条命令，将采集结果写入新目录。核对清单后把新生成的两个 `round3.*` 文件放入 `supplement/`，用 `sha256sum supplement/* > supplement.sha256` 更新增补校验清单并重建。若已存在 `round3.*`，在第二条命令中加入 `--merge`，且只提供未入库的新响应。测试命令为 `python3 -m unittest -v`，浏览器测试还需要 Chromium 和日文字体。
