# 候选评测题（待确认）

共 20 条 answerable 候选问题。合并后评测集共 50 条（40 条答案 + 10 条负样本）。

> 每条都附了证据片段，重点确认：标准答案有没有说错、gold chunk 是不是真正回答问题的片段。

## 1. constants/config.js 里集中管理了哪些配置？

- **gold_chunk_ids**：`redbean-guide.md#p1#c6`、`redbean-guide.md#p1#c7`
- **标准答案**：集中管理 STORAGE_KEYS、DATABASE_VERSION、PAGE_SIZE、MAX_IMAGES（9 张）、MAX_IMAGE_SIZE（10MB）和 THEME；目的是改上限只改一处，避免存储 key 写错。

证据片段：

- `redbean-guide.md#p1#c6`（redbean-guide.md 第 1 页）：DATABASE: 'DIARY_DATABASE',   SETTINGS: 'DIARY_SETTINGS',   THEME: 'DIARY_THEME',   DRAFT: 'DIARY_DRAFT' };  const DATABASE_VERSION = 1;  const PAGE_SIZE = 10;  const MAX_IMAGES = 9;  const MAX_IMAGE_SIZE = 10 * 1024 * 1…
- `redbean-guide.md#p1#c7`（redbean-guide.md 第 1 页）：说：** 所有魔法值集中管理，改上限只改一处；`STORAGE_KEYS` 避免字符串 key 写错。 （`PAGE_SIZE`、`DATABASE_VERSION`、`THEME` 目前还没用上，属于预留。）  ---  ### 3.2 存储层 StorageService（v1 设计，最新见 3.15）  > ⚠️ 下面展示的是 v1 的单 key 设计，用于理解演进。当前代码已升级为 v2（索引 + 每篇日记独立 key），请以 …

## 2. 日记标题和正文的长度上限分别是多少？

- **gold_chunk_ids**：`redbean-guide.md#p1#c24`、`redbean-guide.md#p1#c25`
- **标准答案**：标题最多 100 个字符，正文最多 20000 个字符；图片最多 9 张。校验不通过会直接返回错误，不写入存储。

证据片段：

- `redbean-guide.md#p1#c24`（redbean-guide.md 第 1 页）：'日记数据不能为空'     };   }    if (     !diary.title ||     !diary.title.trim()   ) {     if (       !diary.content ||       !diary.content.trim()     ) {       return {         valid: false,         message: '请至少填写标题或正文'     …
- `redbean-guide.md#p1#c25`（redbean-guide.md 第 1 页）：eturn {       valid: false,       message: '正文不能超过20000个字符'     };   }    if (     Array.isArray(diary.images) &&     diary.images.length > 9   ) {     return {       valid: false,       message: '最多添加9张图片'     };   }   …

## 3. createId 如何降低 ID 碰撞概率？

- **gold_chunk_ids**：`redbean-guide.md#p1#c26`
- **标准答案**：用 diary_ 前缀 + Date.now().toString(36) 缩短时间戳 + 随机后缀；同一毫秒内靠随机后缀降低碰撞，前缀方便调试。

证据片段：

- `redbean-guide.md#p1#c26`（redbean-guide.md 第 1 页）：rn 'diary_' +     Date.now().toString(36) +     '_' +     Math.random().toString(36).substring(2, 10); }  module.exports = {   createId }; ```  **要能说：** `Date.now().toString(36)` 把时间戳转 36 进制缩短；加随机后缀降低同一毫秒内碰撞概率；带前缀方便调试。  …

## 4. 自定义 tabBar 如何知道当前选中哪一项？

- **gold_chunk_ids**：`redbean-guide.md#p1#c59`、`redbean-guide.md#p1#c62`
- **标准答案**：用 getCurrentPages() 取页面栈最后一页的 route，与 tabBar 的 list 比对得到 selected；组件 attached 和 pageLifetimes.show 都调用 updateSelected，切页后也能刷新高亮。

证据片段：

- `redbean-guide.md#p1#c59`（redbean-guide.md 第 1 页）：},       {         pagePath: "/pages/settings/settings",         text: "我的",         icon: "🌷"       }     ]   },    lifetimes: {     attached() {       this.updateSelected();     }   },    pageLifetimes: {     show() { …
- `redbean-guide.md#p1#c62`（redbean-guide.md 第 1 页）：l(err) {           console.error("底部导航跳转失败：", err);         }       });     }   } }); ```  **要能说：**  - `app.json` 里 `"custom": true` 表示用自定义 tabBar，界面由这个组件渲染。 - 自定义 tabBar 不会自动高亮，必须自己算：`getCurrentPages()` 取当前页面栈最后一页的 `rou…

## 5. 删除图片时为什么不立刻删除文件？originalImages 有什么作用？

- **gold_chunk_ids**：`redbean-guide.md#p1#c98`
- **标准答案**：编辑时用户可能取消，立刻删文件会丢图；loadDiary 把原图片存到 originalImages，保存成功后对比 images，只删除被移除的旧文件。

证据片段：

- `redbean-guide.md#p1#c98`（redbean-guide.md 第 1 页）：{     const kept = new Set(this.data.images || []);      (this.data.originalImages || []).forEach(path => {       if (!kept.has(path)) {         ImageService.deleteImage(path);       }     });   }, ```  **要能说：**  - `load…

## 6. AI 云函数的模型名怎么配置？默认是什么？

- **gold_chunk_ids**：`redbean-guide.md#p1#c70`、`redbean-guide.md#p1#c72`
- **标准答案**：默认 deepseek-chat，可以用环境变量 DEEPSEEK_MODEL 覆盖；云函数还要求 Node 18+ 的全局 fetch，缺失时会返回明确错误。

证据片段：

- `redbean-guide.md#p1#c70`（redbean-guide.md 第 1 页）：tent: item.content.slice(0, 3000)     });   } }); ```  ```js if (typeof fetch !== 'function') {   return {     success: false,     error: '云函数运行时需要 Node 18 及以上（缺少 fetch）'   }; }  const requestBody = {   // 可用环境变量覆盖模型名；官方…
- `redbean-guide.md#p1#c72`（redbean-guide.md 第 1 页）：SON，并设置 `response_format: { type: 'json_object' }`；返回后再 `JSON.parse`，parse 失败有兜底。 5. **错误分层**：缺 key / 空输入 / 超长 / 上游非 2xx / 解析失败 / 未知异常，全部返回 `{ success: false, error }`。 6. **模型名可配置**：默认 `deepseek-chat`，可用 `DEEPSEEK_MODEL…

## 7. 小程序启动时做了哪些初始化？

- **gold_chunk_ids**：`redbean-guide.md#p1#c85`、`redbean-guide.md#p1#c86`
- **标准答案**：onLaunch 里获取系统信息、初始化云开发，然后 initDatabase 调 DiaryService.ensureMigrated() 建索引/迁移旧数据；主题从 getSettings() 读，迁移失败保留旧数据下次重试。

证据片段：

- `redbean-guide.md#p1#c85`（redbean-guide.md 第 1 页）：y {       this.globalData.systemInfo = wx.getSystemInfoSync();     } catch (error) {       console.error('获取系统信息失败', error);     }   },    initDatabase() {     try {       // 首次启动或旧版数据升级：迁移到「索引 + 每篇日记一个 key」       DiaryS…
- `redbean-guide.md#p1#c86`（redbean-guide.md 第 1 页）：ettings && settings.theme ? settings.theme : 'light';   } }); ```  **要能说：**  - `onLaunch` 是全局只执行一次的生命周期，适合做初始化。 - 云开发 `wx.cloud.init` 必须在使用 `callFunction` 之前调用。 - `initDatabase` 现在调用 `DiaryService.ensureMigrated()`：首次启动建…

## 8. 备份文件为什么要先删旧的再写新的？

- **gold_chunk_ids**：`redbean-guide.md#p1#c77`
- **标准答案**：避免本地备份文件无限累积；只删除 USER_DATA_PATH 下的旧备份，删失败也忽略，因为文件可能已经不存在。

证据片段：

- `redbean-guide.md#p1#c77`（redbean-guide.md 第 1 页）：// 删除上一次的备份文件，避免本地文件无限累积 const oldBackupPath = wx.getStorageSync('diary_latest_backup_path');  if (   oldBackupPath &&   oldBackupPath.indexOf(wx.env.USER_DATA_PATH) === 0 ) {   try {     fs.unlinkSync(oldBackupPath);   …

## 9. 没有微信环境时，单元测试怎么模拟本地存储？

- **gold_chunk_ids**：`redbean-guide.md#p1#c105`、`redbean-guide.md#p1#c106`
- **标准答案**：用 Map 模拟 global.wx 的 getStorageSync/setStorageSync/removeStorageSync/clearStorageSync；纯函数直接测，存储逻辑通过 mock 测，不依赖真实小程序环境。

证据片段：

- `redbean-guide.md#p1#c105`（redbean-guide.md 第 1 页）：e = new Map(Object.entries(initial));    global.wx = {     getStorageSync(key) {       return store.has(key) ? store.get(key) : '';     },     setStorageSync(key, value) {       store.set(key, value);     },     removeSt…
- `redbean-guide.md#p1#c106`（redbean-guide.md 第 1 页）：est，零依赖。 - 纯函数（日期、日历、统计、校验、备份）直接测；存储逻辑用内存 Map 模拟 `wx`。 - 覆盖迁移：旧 `DIARY_DATABASE` → v2 索引 + 单篇 key，且重复迁移幂等。 - 覆盖 CRUD、置顶排序、导入去重、快照导出。  ---  ## 4. 简历上可以这样写  > - 基于微信原生小程序 + 云开发独立完成本地日记应用：数据层封装 `StorageService / DiaryServic…

## 10. 为什么把「私密」文案改成「仅本机保存」？

- **gold_chunk_ids**：`redbean-guide.md#p1#c108`
- **标准答案**：「私密」文案容易暗示加密；改成「仅本机保存」更准确，避免过度承诺。

证据片段：

- `redbean-guide.md#p1#c108`（redbean-guide.md 第 1 页）：ils/statistics.js`、`constants/mood.js`、`constants/weather.js` | | 4 | 保存后重置表单 | | 5 | 编辑时保留图片，不再清空 | | 6 | 标题/正文 `maxlength` 与校验统一为 100 / 20000 | | 7 | 「私密」文案改为「仅本机保存」，不再暗示加密 | | 8 | 主题改从 `database.settings` 读取 | | 9 | 删…

## 11. 编辑器页面如何同时支持新建和编辑日记？

- **gold_chunk_ids**：`redbean-guide.md#p1#c35`、`redbean-guide.md#p1#c36`
- **标准答案**：onLoad 判断 query：有 options.id 就 loadDiary(id) 进入编辑；有 options.date 就作为日记日期；都没有则新建。用 navigateTo 传 query，不再用 Storage 中转。

证据片段：

- `redbean-guide.md#p1#c35`（redbean-guide.md 第 1 页）：ons) {     const today = formatDate(new Date());     const dateFromCalendar =       options && /^\d{4}-\d{2}-\d{2}$/.test(options.date || '')         ? options.date         : '';      this.setData({       diaryDate: date…
- `redbean-guide.md#p1#c36`（redbean-guide.md 第 1 页）：, ```  **要能说：**  - `options.id` 来自详情页 `navigateTo('...?id=xxx')`，走编辑模式。 - `options.date` 来自日历页 `navigateTo('...?date=YYYY-MM-DD')`，指定日记归属日期。 - **`navigateTo` 支持 query 参数**，所以不需要再用 Storage 中转（旧版用 `setStorageSync` + `onSho…

## 12. 日期解析为什么用中午 12 点而不是 0 点？

- **gold_chunk_ids**：`redbean-guide.md#p1#c34`
- **标准答案**：new Date(y,m,d,0,0,0) 在部分时区或夏令时切换日会落到前一天 23 点，导致日期串位；用中午 12 点更稳。

证据片段：

- `redbean-guide.md#p1#c34`（redbean-guide.md 第 1 页）：d{2}$/.test(dateString)) {     return Date.now();   }    const parts = dateString.split('-');    return new Date(     Number(parts[0]),     Number(parts[1]) - 1,     Number(parts[2]),     12, 0, 0   ).getTime(); } ```  *…

## 13. 首页搜索支持哪些字段？

- **gold_chunk_ids**：`redbean-guide.md#p1#c31`
- **标准答案**：支持标题、正文和标签；搜索前统一 trim().toLowerCase()，标签用 join(' ') 拼成字符串后 includes，实现大小写不敏感。

证据片段：

- `redbean-guide.md#p1#c31`（redbean-guide.md 第 1 页）：result = result.filter(item => item.isPinned);     }      if (keyword) {       result = result.filter(item => {         const title = String(item.title || '').toLowerCase();         const content = String(item.content ||…

## 14. 新建日记时 createdAt 和 updatedAt 分别怎么取值？

- **gold_chunk_ids**：`redbean-guide.md#p1#c14`、`redbean-guide.md#p1#c15`
- **标准答案**：createdAt 优先使用日历传入的日期，没有就用当前时间；updatedAt 始终用当前时间。编辑时 DiaryService.update 会保留原 createdAt。

证据片段：

- `redbean-guide.md#p1#c14`（redbean-guide.md 第 1 页）：新建日记   create(data) {     const now = Date.now();      // 优先使用日历传入的日期，没有传入则使用当前时间     const createdAt = data && Number.isFinite(data.createdAt)       ? data.createdAt       : now;      const diary = {       title: '',   …
- `redbean-guide.md#p1#c15`（redbean-guide.md 第 1 页）：: createId(),        // 使用用户选择的日期       createdAt: createdAt,        // 更新时间仍然使用当前时间       updatedAt: now     };      const validation = validateDiary(diary);      if (!validation.valid) {       return {         success:…

## 15. 首页 applyFilter 为什么基于 this.data.diaries 而不是重新读存储？

- **gold_chunk_ids**：`redbean-guide.md#p1#c32`
- **标准答案**：先把原始日记加工成带展示字段的数组，再在内存里筛选，避免重复读存储；搜索统一 trim/lower，标签 join 后 includes。

证据片段：

- `redbean-guide.md#p1#c32`（redbean-guide.md 第 1 页）：);       });     }      this.setData({       displayDiaries: result     });   }, ```  #### 新建入口（本次已改）  ```js   // 新建日记   createDiary() {     wx.navigateTo({       url: '/pages/editor-form/editor-form'     });   }, ```  *…

## 16. 保存日记成功后做了哪些收尾？

- **gold_chunk_ids**：`redbean-guide.md#p1#c42`、`redbean-guide.md#p1#c43`
- **标准答案**：清草稿、resetForm 复位表单，再 navigateBack；如果返回失败则兜底 switchTab 到日历；setTimeout 500 是为了让 Toast 先显示。

证据片段：

- `redbean-guide.md#p1#c42`（redbean-guide.md 第 1 页）：oast({       title: '已保存到 ' + saveDate,       icon: 'success'     });      setTimeout(() => {       // 保存成功后重置表单，避免返回时残留上一篇内容       this.resetForm();        wx.navigateBack({         delta: 1,         fail: () => {      …
- `redbean-guide.md#p1#c43`（redbean-guide.md 第 1 页）：,       mood: '',       weather: '',       tags: [],       tagInput: '',       images: [],       isPrivate: true,       isPinned: false,       isEdit: false,       diaryDate: formatDate(new Date())     });   }, ```  **要能…

## 17. 存储 v2 的迁移完成标记 key 叫什么？

- **gold_chunk_ids**：`redbean-guide.md#p1#c87`
- **标准答案**：迁移完成标记的 key 叫 DIARY_MIGRATION_V2，迁移成功后写入，用来判断是否还需要迁移。

证据片段：

- `redbean-guide.md#p1#c87`（redbean-guide.md 第 1 页）：ices/DiaryService.js)、[services/StorageService.js](https://github.com/fyue-duo/ReaBeanDiary/services/StorageService.js)  **为什么改？**  v1 把所有日记塞进 `DIARY_DATABASE` 一个 key。微信单个 key 上限 **1MB**；5000 字正文约 15KB，约 60 篇长文就会写失败，用户会看…

## 18. 迁移成功后旧的 DIARY_DATABASE 怎么处理？

- **gold_chunk_ids**：`redbean-guide.md#p1#c92`
- **标准答案**：迁移成功后删除旧 DIARY_DATABASE key；顺序是先写 item、索引和完成标记，再删旧 key，避免失败时丢数据。

证据片段：

- `redbean-guide.md#p1#c92`（redbean-guide.md 第 1 页）：legacy.settings) || { ...DEFAULT_SETTINGS }   };    if (!StorageService.saveIndex(index)) {     // 索引写失败时保留旧数据，下次启动重试     return;   }    StorageService.setMigrationFlag();   StorageService.removeLegacyDatabase();   migra…

## 19. getAll 的缓存什么时候失效？

- **gold_chunk_ids**：`redbean-guide.md#p1#c92`、`redbean-guide.md#p1#c95`
- **标准答案**：getAll 会把结果缓存在内存里；任何写操作（创建、更新、删除、导入、迁移）后调用 invalidateCache()，下次读取重新读索引。

证据片段：

- `redbean-guide.md#p1#c92`（redbean-guide.md 第 1 页）：legacy.settings) || { ...DEFAULT_SETTINGS }   };    if (!StorageService.saveIndex(index)) {     // 索引写失败时保留旧数据，下次启动重试     return;   }    StorageService.setMigrationFlag();   StorageService.removeLegacyDatabase();   migra…
- `redbean-guide.md#p1#c95`（redbean-guide.md 第 1 页）：.add(diary.id);     added++;   });    if (added > 0 && !writeIndex(index)) {     failed += added;     added = 0;   }    if (added > 0) {     invalidateCache();   }    return { added, failed }; } ```  **要能说：**  - 迁移顺序：**写…

## 20. AI 云函数的错误分层包括哪些情况？

- **gold_chunk_ids**：`redbean-guide.md#p1#c72`
- **标准答案**：云函数把错误分层：缺 key、空输入、超长、上游非 2xx、JSON 解析失败、未知异常，统一返回 { success: false, error }。

证据片段：

- `redbean-guide.md#p1#c72`（redbean-guide.md 第 1 页）：SON，并设置 `response_format: { type: 'json_object' }`；返回后再 `JSON.parse`，parse 失败有兜底。 5. **错误分层**：缺 key / 空输入 / 超长 / 上游非 2xx / 解析失败 / 未知异常，全部返回 `{ success: false, error }`。 6. **模型名可配置**：默认 `deepseek-chat`，可用 `DEEPSEEK_MODEL…
