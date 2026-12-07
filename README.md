# 100bcards · 1000亿分之一

一个纯静态的网页收集游戏：每张人物卡代表历史上真实存在过的人。线上站点：

- <https://100bcards.pbhh.net/>
- <https://100bcards.com/>

没有构建步骤。`index.html` 只直接引用 `styles.css`、`js/i18n/index.js` 和 `js/i18n/loader.js`；loader 按浏览器语言只加载需要的包：中文和繁体不加载语言包，其他语言加载 `en`（兜底）加当前语言包，然后加载 `js/data.js` 和 `js/app.js`。各语言的愿望模板（`wishTemplates`）也放在语言包里，只在当前语言展开。

## 目录结构

```
index.html              页面骨架，静态引用的 js/css 都带 ?v=<build>
styles.css              全部样式
data/
  historical.js         历史人物：主表、画像档案、编辑天赋、merit
  world.js              文化档案、出生锚点、国家时间线、地区储备
  abilities.js          天赋与技能定义
js/app.js               游戏逻辑、卡池、抽卡、存档
js/i18n/
  index.js              window.I18N 注册表
  loader.js             按浏览器语言加载语言包、名称数据和 data/*.js，再加载 app.js
  en.js / ja.js / ...   各语言包（含该语言的文本和愿望模板 `wishTemplates`；zh 直接用页面里的中文；zh-Hant 没有文件，运行时由 toHant 转繁体）
  names.js              各文化的拉丁/本地文字姓名数据（仅非中文加载）
  traditional.js        简→繁转换字符、词组和例外（仅 ja / zh-Hant 加载）
  late.js               卡包名、特殊愿望、礼物/市场标签、巴菲特资料等后补翻译
scripts/
  bump_assets.py        按资源内容重写 index.html 的 ?v= 版本号
  sync_deploy.py        bump + 对比远端 md5 + 只上传有变化的文件
.data/                  历史人物源数据、抓取结果（工作目录，不是站点）
.tmp/                   一次性迁移脚本、测试脚本、备份（工作目录，不是站点）
.backup/                早期单文件版备份
```

## 本地预览

```powershell
python -m http.server 8000
# 打开 http://localhost:8000/
```

`data/historical.js` 约 1.1 MB，首次加载稍慢；`world.js` 约 190 KB。

## 部署

需要 Python 3 和可用的 OpenSSH（`ssh` / `scp`），并已配置到服务器的免密登录。部署目标写在 `scripts/sync_deploy.py` 的 `--host` / `--root` 默认值里。

```powershell
# 只看会更新哪些文件，不上传
python scripts\sync_deploy.py --dry-run

# 正式同步
python scripts\sync_deploy.py
```

`sync_deploy.py` 会：

1. 调用 `bump_assets.py`，按页面和运行时引用的所有本地 js/css 内容算 md5 前 8 位（包括 `data/*.js`、`js/app.js` 和整个 `js/i18n/`），把 `?v=<build>` 幂等重写进 index.html；
2. 通过一次 SSH `md5sum` 对比 index.html + 全部本地资源的远端哈希（按需加载的语言包也会参与对比和上传）；
3. 只 `scp` 内容不同或远端缺失的文件（自动建子目录）；
4. 上传后再校验一遍 md5，不一致直接报错；
5. 打印改动清单和最终 build id。

也可以单独跑 `python scripts\bump_assets.py`，只更新版本号、不上传。

> Git Bash 会把 `--root /root/...` 自动转换成 Windows 路径；如果手动指定 `--root`，需要加 `MSYS_NO_PATHCONV=1`。PowerShell 下没有这个问题。

### 缓存策略（重要）

服务器 nginx 对 `index.html` 发 `Cache-Control: no-cache`，对 `js` / `css` 发 `public, max-age=31536000, immutable`。

因此：

- **只要改了任何 js/css，必须先跑 `bump_assets.py`（或直接用 `sync_deploy.py`），再推 index.html。** 版本号变了 URL 才会变，浏览器才会重新下载；漏掉这一步，老用户会被 immutable 缓存钉在旧文件上。
- 只改 index.html 的文字/结构时，版本号不用变，同步脚本仍然会检测到 HTML 变化并单独上传。
- 服务器上的旧文件不会被删除；改名/删除引用后想清理，需要手动处理。

### nginx 配置

站点配置在服务器的 `/etc/nginx/conf.d/100bcards.conf`，关键片段：

```nginx
location = /index.html {
    add_header Cache-Control "no-cache";
}

location ~* \.(js|css)$ {
    add_header Cache-Control "public, max-age=31536000, immutable";
}

location / {
    try_files $uri $uri/ /index.html;
}
```

改完配置后 `nginx -t && systemctl reload nginx`；只传静态文件不需要 reload。

## 新增历史人物

数据分散在三个地方，改动时要保持一致：

`data/historical.js`

- `HISTORICAL_ROWS_ALL`：每行
  `[id, 名字, 分类, 头衔, 生月, 生月值, 生日, 卒月, 卒月值, 地点, 区域, 国家, 女, 保留, QID, 天赋, 拉丁名, 颜值, 幸福, 卒日?]`
  - `生月 = 年份 × 12 + (月 − 1)`；月份未知用 +6，生月值记 0
  - 公元前按天文纪年存（公元前 259 年存 −258）
  - 表里存的是**混淆前** id；运行时 id = `__u(id)`（app.js 顶部）
  - 主表只放已故人物。20 位仍在世的现代人物已移入表后的块注释（含原职业码），启用时按注释说明把行和职业码加回，并补天赋/merit/fame
- `HISTORICAL_EDITORIAL_TALENTS`：以**运行时 id** 为键，值是 `[能力名, 排行, 起始月龄]` 列表；每个会进入卡池的行都必须有键
- `FAMOUS_MERIT_BY_NAME`：以**拉丁名**为键，merit 4=UR、3=SSR、2=SR、1=R

`js/app.js`

- `HISTORICAL_OCCUPATION_CODES_ALL`：与 `HISTORICAL_ROWS_ALL` 等长同序的职业码
- 新增人物不要插入 `HISTORICAL_FAME_ORDER_ALL`（会打乱旧卡排名）；在 `historicalFame.set(BUFFETT_ID, 937);` 之后的 override 循环里加 `[运行时 id, 名气名次, 顺序]`

改完跑 `python scripts\sync_deploy.py` 即可。本地 `.tmp/split/append_people_*.js` 里的一次性追加脚本（不入库）如果要复用，把 `DATA` 指向 `data/historical.js`。

## 数据与存档

- 存档在浏览器 localStorage，键名 `human-archive-pixel-2`。
- 人物 id 在页面加载时统一混淆，旧存档/礼物码由 `load()` 和 `giftSeal.decode` 做兼容。
- 历史人物生卒与 QID 主要来自 Wikidata；加人前按 QID 查重（表里不少人用别名收录，比如嬴政/李世民/玄烨）。
