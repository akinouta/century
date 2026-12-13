# Century 历史资料增补

2026 年 12 月 13 日整理。基线为 [v0](https://github.com/akinouta/century/tree/v0)，提交 `0a5084bc9bce1b9925d685d47c4a64993b843917`。本分支的增补资料保存在 `supplement/`，未改写 `archive/`、`site/`、原有截图或 `original.sha256`。

## 怎么看

运行 `python3 website/serve.py`，在服务地址打开以下路径。也可浏览 `website/public/` 下的静态页面。站内表单仅供查看。

| 路径 | 内容 |
| --- | --- |
| [forum.html#scope=latest](website/public/forum.html#scope=latest) | 本轮首次收录的发言 |
| [forum.html#scope=listing](website/public/forum.html#scope=listing) | 仅存目录，点“原目录”可定位到原页 |
| [archive.html#view=latest](website/public/archive.html#view=latest) | 第二轮快照、演出旧版与宣传图 |
| [archive.html#view=past&q=mode%3Dran](website/public/archive.html#view=past&q=mode%3Dran) | 2004 至 2005 年的「発言ランク」 |
| [forum.html#scope=new](website/public/forum.html#scope=new) | 两轮增补的帖子。可输入日文关键词、昵称或 `#编号` |
| [forum.html#board=ai&topic=1](website/public/forum.html#board=ai&topic=1) | 2003 年 11 月 10 日「新BBSです」和 12 条回复 |
| [archive.html#view=added](website/public/archive.html#view=added) | 两轮直接取回的页面和文件 |
| [archive.html#view=pictures](website/public/archive.html#view=pictures) | 历史图片，点缩略图打开原尺寸文件 |
| [archive.html#view=past](website/public/archive.html#view=past) | 全部历史条目，含相同内容的多个日期与核验通过的本地还原页 |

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

## 如何核对来源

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
- 历史目录共 3,717 条，含基线 827 条、增补 1,571 条、同址同内容复用 857 条，以及本地核验还原的 462 条问答板引用页。引用页沿用同主题的原文，仅调整展示顺序、版式和引用框，整份文件校验通过才输出。本地还原和同内容复用均不作为新响应写入 WARC。
- 合并索引后共 4,455 种摘要，原始响应匹配 2,464 种，本地核验还原 477 种。尚未匹配的 **1,514 种**均来自主论坛 `bbs/index.cgi`，其中 1,513 种对应带引用参数 `IN` 的地址。这些地址引用的 1,247 个不同发言编号均有本地正文，页面中还可能有其他发言。剩下的一个普通分页是 2004 年 10 月 17 日的 `?no=0&page=5`，回放会跳到同年 12 月 20 日，两份索引摘要不同，未用后者替代。不同的引用、分页和空回复表单均可能产生独立摘要，无法由此推算缺失帖子数。

## 仍可补充的资料

最有用的是先取りBBS 的网页另存文件、`bbs/g2.gif`、`img/bbs_20021121_02a.gif`、`aichat/rooms.html`、`radiomenu.htm` 及 `s01304.htm`。有日期和原网址的截图也可以帮助核对版式。请勿提供密码、Cookie、私信或会员区资料。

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
python3 wayback.py /tmp/century-next /tmp/century-merged --merge --label round2
```

第二条命令把本轮下载和已存增补合并到新目录，不会改写任何既有归档。核对新清单后，可在分支副本中用新生成的两个 `round2.*` 文件替换 `supplement/` 内的同名文件，更新增补校验清单并重建。测试命令为 `python3 -m unittest -v`，浏览器测试还需要 Chromium 和日文字体。
