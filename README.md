# Century ｜ 川嶋あい粉丝站离线保存

**第四轮历史资料增补版**　运行 `python3 website/serve.py`。在 `/forum.html#scope=compact` 可查这次新认出的 131 个普通主题，在 `/forum.html#scope=refs` 看转贴、删除公告和编号线索，在 `/forum.html#scope=versions` 对照正文改动。另可从 `/bbs/sakidori.html` 进入「先取りBBS」，从 `/aichat/` 进入聊天室。校验方法、来源与未找回的页面见[增补记录](RECOVERY.md)。以下说明和数字对应完整保留的 `v0` 基线。

本版保存了 [Century 现站](https://www.century.st/) 的公开页面和一批 [Internet Archive 历史快照](https://web.archive.org/web/*/http://www.century.st/)。采集日期为 2026 年 12 月 13 日。原站标题为「川嶋あいファンサイト“Century”」。据[站方介绍](https://www.century.st/about.shtml)，网站于 2002 年 11 月 21 日开设，川嶋あい于同年 12 月 24 日为它取名。

## 浏览

完整解压后，在含 `replay.py` 的文件夹执行 `python3 replay.py`，Windows 可用 `py replay.py`。用浏览器打开终端打印的地址。服务只监听本机，按 Ctrl+C 停止。若端口被占用，可运行 `python3 replay.py --port 0`。离线浏览只需 Python 标准库。

| 入口 | 可以看到什么 |
| --- | --- |
| [site/index.html](site/index.html) | 按现站上下框架浏览。底部点 AIMANIA，再从左侧 LIVEMANIA 选择年份和场次。 |
| [site/2003/index.html](site/2003/index.html) | 2003 年 11 月一周年首页，带当时的导航。 |
| [site/archive.html](site/archive.html) | 另附的中文资料目录。可按标题、开头文字、文件名、分类或快照年份筛选。选“失效页补档”可直接打开旧留言板、FAQ 或 2017 年向日葵花篮照片。 |

在服务地址末尾加上 `2003/index.html` 或 `archive.html` 即可分别打开后两个入口。单独的阅读版把 `site/` 下的文件直接放在 `Century/` 内。浏览器允许本地框架时也可双击 HTML。验证使用了本机 HTTP 服务。建议在电脑上用支持日文字体的浏览器按 100% 缩放查看。

## 现站保存情况

本次从首页、框架、菜单选项、链接和[补充地址](archive/seeds.txt)发现公开内容。主站使用原有的 Shift_JIS 等编码，保留了分框比例、旧式表格、原文、图片和原有拼写。服务器计数、公告等停留在保存时。阅读副本调整了本地路径、扩展名及必要的编码声明，对失效的广告框保留空位。外站链接仍可能联网。

| 项目 | 数量与说明 |
| --- | --- |
| 现站采集 | 1,559 个 Century 地址，加 3 个用于页面显示的外站资源，共 1,562 条响应 |
| 成功返回的站内 HTML | 1,405 个地址。两对首页别名对应同一文件，另有 1 个空响应。目录收录 1,402 个非空页面文件 |
| 资料 | 其中有 1,112 个演出资料页，覆盖 2002 至 2023 年。另有 72 个非空歌曲页和 78 个周边相关页。页数不等于活动或作品数 |
| 成功保存的站内非 HTML 文件 | 106 个 JPEG、34 个 GIF、1 个图标、1 份圣诞演出 PDF |
| 错误和空页 | 6 个 HTTP 404、5 个 500、1 个 403。歌曲「僕たちは...」的 `s01304.htm` 返回 200，内容为 0 字节 |
| 失效页补档 | 在 6 个失效地址下找到共 21 份同址快照。目录单列，未覆盖现站响应。参见[逐项对照表](archive/recovery.json) |

现站原有的失效链接会显示保存的错误正文、空白或缺图。外部宣传图、过时广告、Flash、聊天室内框等有缺失。未登录会员区，未保存需要认证的词典等页面，未重建 CGI、发帖、实时聊天、会员登录或计数后台。站内自动加载的资源尽量本地化。所有站外网站并未整站采集。具体见 [gaps.json](archive/gaps.json) 和 [history-report.json](archive/history-report.json)。

## 历史版本与来源

共保存 **827 份历史响应**，其中 807 份为 HTML。最早的索引时间是 2003 年 11 月，最晚为 2026 年 5 月。包括 71 份首页及导航相关快照、490 份 aibbs 相关文件、110 份问答板文件、7 份聊天室资料和 149 份其他旧资料。这些数字包含不同日期、分页、图片和部分只有回复表单的页面，不代表独立帖子数。日期按 UTC 记录。

一周年首页的三部分分别按照 2003 年 11 月索引中的内容摘要组装。正文是 11 月 21 日的原始快照。另两份文件采用能与当月摘要吻合的存档。详见 [2003.json](archive/2003.json) 和[复原截图](evidence/2003.png)。

| 部分 | 2003 年索引日期 | 实际取回的快照 |
| --- | --- | --- |
| 外框 | 11 月 18 日 | [2007 年 10 月 19 日](https://web.archive.org/web/20071019044059id_/http://www.century.st:80/) |
| 首页正文 | 11 月 21 日 | [2003 年 11 月 21 日](https://web.archive.org/web/20031121123300id_/http://www.century.st:80/indexa.shtml) |
| 底部导航 | 11 月 21 日 | [2004 年 12 月 4 日](https://web.archive.org/web/20041204072023id_/http://www.century.st:80/b.htm) |

旧版中的链接优先指向同址、日期接近的已存页面，讨论版还按主题和分页面匹配。没有对应快照时可能转到本次采集的现站文件。标志、部分栏目图片及聊天室的两个小图标取自现站。旧版跨越多次抓取，无法确认所有素材在同一天的显示状态。浏览副本禁用旧讨论区脚本、表单提交和未收录的站内 CGI 跳转，原始响应另存。

- [history.json](archive/history.json) 逐项记录来源、抓取时间、CDX 摘要、实际摘要和离线文件名。822 项与 CDX 的 SHA-1 一致。其余 5 项是 2005 年的 15×15 GIF。它们与 CDX 摘要不符，但各自在两个不同时间的回放中得到相同字节，能够正确解码。交叉验证地址见 `corroborated_by`。这些图标不计入 CDX 验证通过数。
- [sources.cdx.json](archive/sources.cdx.json) 保留本次筛选出的 5,120 条公开历史索引记录。回收时按内容去重，讨论区优先保存同一主题和分页中有较多正文的版本。部分回放返回重定向、404 或持续的 503，历史收录仍有缺口。
- [coverage.json](archive/coverage.json) 将索引摘要与两个 WARC 的实际字节对照。4,325 种摘要中，906 种在本地找到相符内容，覆盖 1,234 条索引记录。同一文件可能对应多次抓取。未匹配摘要可用于继续补收。

## 长期保存与验证

请同时保留 `archive/` 和重建工具。不要在文本编辑器中批量转换原有日文网页编码或换行符。完整保存包内含阅读版的全部文件。原作品、照片和留言的权利归原作者等相应权利人所有。供本地保存查阅，公开转载前请确认授权并保护发言人隐私。

- `archive/century.warc.gz`、`archive/history.warc.gz` 保存解开 HTTP 传输压缩后的响应体原字节、状态及选定的 HTTP 头，不保存 Cookie。历史 WARC 指向实际取得响应的 Wayback 回放地址。WARC 日期是本次采集时间，原快照日期另见 `capture_utc`。
- 对应的 `century.json` 和 `history.json` 包含地址、字节数、SHA-256、压缩记录的起始偏移和本地路径。重建时逐条核对，避免把已经改写链接的浏览副本误当作保存原件。
- [现站截图](evidence/original/home.png) 和[比对结果](evidence/comparison.json) 来自 Chromium 156.0.8078.79、日语环境、东京时区、1280×960 视口。首页、ABOUT、AIMANIA、DISCOGRAPHY、歌迷会公开首页、手机版首页和 2023 年 9 月 9 日演出页共 7 个首屏，均获得零像素差异。AIMANIA 的动态 GIF 逐帧取样，未遮盖动画区域。字体、浏览器、视口和动画时机都会影响对比结果。这项检查只覆盖上述 7 个首屏。
- 对现站 1,404 个非空 HTML 响应，去除脚本与样式、合并空白后逐个比较正文文本，结果一致。另验证站内相对链接目标、历史版导航、票根图片、窄屏检索、留言板只读和失效页补档。从两份 WARC 离线重建后，`site/` 的 2,392 个文件与发布副本逐字节一致。

### 从保存包重建

在完整保存包的根目录运行。使用 Python 3.11 以上版本，本次为 3.12。依赖安装后，重建过程无需访问原站、互联网档案馆或浏览器。请指定一个新的输出目录。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python restore.py restored
python3 restored/replay.py
```

### 复查

运行浏览器检查需要 Chromium 和日文字体。系统缺少 Chromium 时可以先运行 `.venv/bin/python -m playwright install chromium`。

```sh
diff -qr site restored/site
.venv/bin/python -m unittest -v
.venv/bin/python compare.py site evidence/original /tmp/century-comparison
.venv/bin/python coverage_cdx.py
.venv/bin/python release.py /tmp/century-packages
```

`collect.py` 从当前站点采集，`history.py` 按历史索引取回公开快照。`build_site.py` 和 `build_history.py` 把采集缓存转换为归档和阅读副本。`century.py` 是另附的单页记录与回放工具。再次采集时请另用新目录，保留本版原件与时间信息。
