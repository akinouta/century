# Century 历史资料增补

2026 年 12 月 13 日整理。基线为 [v0](https://github.com/akinouta/century/tree/v0)，提交 `0a5084bc9bce1b9925d685d47c4a64993b843917`。本分支的增补资料保存在 `supplement/`，未改写 `archive/`、`site/`、原有截图或 `original.sha256`。

## 怎么看

运行 `python3 website/serve.py`，在服务地址打开以下路径。也可浏览 `website/public/` 下的静态页面。站内表单仅供查看。

| 路径 | 内容 |
| --- | --- |
| [forum.html#scope=new](website/public/forum.html#scope=new) | 只看新收录的帖子。可输入日文关键词、昵称或 `#编号` |
| [forum.html#board=ai&topic=1](website/public/forum.html#board=ai&topic=1) | 2003 年 11 月 10 日「新BBSです」和 12 条回复 |
| [archive.html#view=added](website/public/archive.html#view=added) | 新取回的页面和文件，按快照日期浏览 |
| [archive.html#view=pictures](website/public/archive.html#view=pictures) | 历史图片，点缩略图打开原尺寸文件 |
| [archive.html#view=past](website/public/archive.html#view=past) | 全部历史条目，含相同内容的多个日期与核验通过的本地还原页 |

## 收录范围

新保存 **947 份** Wayback 响应，含 914 份 HTML、18 份 GIF、14 份 JPEG 和 1 份文本。按 SHA-256 去重后有 868 份内容在基线中未出现。补回了 2011 和 2017 年的首页正文、14 份更新记录、历年简介及唱片页、主论坛和问答板的历史分页、手机版讨论页、宣传图片和聊天记录。聊天室入口指向有记录的分框页，后期维护公告仍可在历史目录查看。

论坛索引按版面和帖子编号去重，收录 **6,225 条有正文的帖子**，其中主论坛 5,777 条，问答板 448 条。相对基线新增 755 条，均在主论坛。原帖的完整日期从 2003 年 9 月至 2008 年 1 月，手机版独有的一条仅保留月日与时间。原文中的删除说明按原样保留。版面列表、引用表单、空白回复页不会单独计数。索引优先采用日期和主题编号齐全的较新显示版本。同串发言按编号合并，未收录的楼层可能形成跳号。点击原页链接可查看实际取回的快照。无法保证所有讨论串完整。

## 如何核对来源

| 文件 | 用途 |
| --- | --- |
| [supplement/additional.warc.gz](supplement/additional.warc.gz)、[additional.json](supplement/additional.json) | 仅保存新取回的 HTTP 200 响应。每条记录含原地址、回放地址、采集时间、长度、WARC 偏移及校验值。保留正文和选定响应头 |
| [live-assets.json](supplement/live-assets.json)、[images.cdx.json](supplement/images.cdx.json)、[availability.json](supplement/availability.json) | 非动态页面的 CDX 补充索引、全域图片索引、20 个指定地址的可用性查询记录。存在索引或时间戳不代表已下载 |
| [website/recovery.json](website/recovery.json) | 重建时计算的统计 |
| [website/identical-sources.json](website/identical-sources.json) | 同地址、同内容，不同抓取日期的来源映射。比较时规范化站点别名、默认端口和参数顺序 |
| [website/quotation-sources.json](website/quotation-sources.json) | 本地还原的问答板引用页，列出输入快照、整页 CDX 摘要和 SHA-256 |
| [website/unmatched.json](website/unmatched.json) | 尚未匹配的内容摘要及候选回放地址。仅存于管理目录，静态服务不对外提供此文件 |

查询 Internet Archive 的 [CDX API](https://web.archive.org/cdx/search/cdx) 时，使用 `www.century.st/*` 并筛选成功的静态响应，排除带查询参数、认证范围和 CGI、PHP 的地址。图片另按 `century.st`、`matchType=domain` 和 `mimetype:image/.*` 查询。仅处理公开内容。新目录使用原始索引与补充静态索引。图片索引作交叉核验，其中的受限目录未抓取。原有索引中的少量站外素材仅限原站引用的具体网址。

回放使用 Internet Archive 的 `id_/` 接口。记录的主键保留 CDX 中的地址。若请求时省去了 HTTP 默认端口，实际请求地址记录在 `requested_url`。核验响应的 Memento 时间与 CDX 时间，并按完整正文计算 Base32 编码的 SHA-1。新增的 928 份响应与 CDX 完全相符，18 份可解码的 GIF 和 1 份与既有首页框架相同的响应摘要不符，已在目录标注。公开索引中的 46 个站内图片路径均有本地文件，这只说明有可读版本。

历史目录共 3,067 条，含基线 827 条、新响应 947 条、同内容复用 831 条、本地还原 462 条。本地还原只调整同一问答主题中已保存的原文卡片顺序、版式和引用框，整页校验通过才输出。还原页和同内容复用页不会作为新的网络响应写入 WARC，也不会增加帖子数。浏览副本会替换链接、停用脚本和提交并添加定位标记。

合并索引后共有 4,446 个不同正文摘要，1,840 个可与保存的原始响应匹配，462 个由本地还原匹配，另有 2,144 个尚未匹配，其中 2,126 个来自论坛，含同一串的引用、回复表单和分页。旧索引的缺口由 3,419 降至 2,144。缺少的摘要数不能用作缺失帖子数。

## 仍可补充的资料

最有用的是先取りBBS 的网页另存文件、`bbs/g2.gif`、`img/bbs_20021121_02a.gif`、`aichat/rooms.html`、`radiomenu.htm` 及 `s01304.htm`。有日期和原网址的截图也可以帮助核对版式。2004 年 2 月的 `l031223.htm` 有索引记录，回放未成功，现站正文仍在。请勿提供密码、Cookie、私信或会员区资料。

## 重建和继续采集

在仓库根目录执行，使用 Python 3.11 以上版本。首次使用时先在虚拟环境安装 `requirements.txt`。离线构建只使用本地资料，输出目录需要是新目录。

```sh
sha256sum --check --quiet original.sha256
sha256sum --check --quiet supplement.sha256
python3 rebuild_web.py rebuilt
python3 rebuilt/serve.py
python3 rebuild_web.py --v0 baseline
```

如需进一步补档，可在互联网档案馆恢复服务后小批量续抓。工具按索引选择未匹配的公开地址，限制频率，遇到限流或网关错误停止，重跑会跳过已保存的响应。

```sh
python3 resume_wayback.py /tmp/century-next --limit 20
python3 wayback.py /tmp/century-next /tmp/century-merged --merge
```

第二条命令把本轮下载和已存增补合并到新目录，不会改写任何既有归档。核对新清单后，可在分支副本中用新生成的两个 `additional.*` 文件替换 `supplement/` 内的同名文件，更新增补校验清单并重建。测试命令为 `python3 -m unittest -v`，浏览器测试还需要 Chromium 和日文字体。
