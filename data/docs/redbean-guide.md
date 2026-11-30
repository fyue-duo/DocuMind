# 红豆日记 · 学习指南（简历准备版）

> **更新说明（2026-11-28）**：项目已完成两轮改造，本文档已同步到最新代码。
> 第一轮：清理重复页面/死代码，修复 P0 问题。旧版提到的 `pages/editor`、`pages/setting`、`components/navigation-bar`、`utils/search.js`、`utils/statistics.js`、`constants/mood.js`、`constants/weather.js` 均已删除。
> 第二轮：存储改为 v2（索引 + 每篇日记独立 key）、接入图片功能、云函数每日配额、新增 35 个单元测试、初始化 git。
> **注意**：3.2 / 3.3 展示的是 v1 设计，用于理解演进；最新实现以 **3.15** 为准。3.14 已同步为最新 `app.js`。

---

## 0. 一句话介绍这个项目

**红豆日记**是一个**微信原生小程序**（不是 uni-app / Taro，没有跨端框架），核心是本地日记应用：写作、日历、统计、搜索、备份恢复，另外接了一个 **DeepSeek AI 心情陪伴**功能（通过微信云函数调用）。

技术栈：

- 微信小程序原生框架（WXML / WXSS / JS / JSON）
- 微信云开发（云函数 `wx-server-sdk`）
- DeepSeek Chat Completions API
- 数据全部存本地 `wx.setStorageSync`（v2：索引 + 每篇日记一个 key）
- 前端零第三方 npm 依赖

---

## 1. 当前分层

```
pages/
  index/          首页：列表、搜索、筛选
  calendar/       日历：42 格、按日查看
  detail/         详情：置顶、删除、编辑入口
  stats/          统计：连续天数、心情分布、周柱状
  settings/       我的：备份恢复、AI 入口
  editor-form/    唯一的写日记 / 编辑页（不是 tab 页）
  ai-chat/        AI 心情陪伴
services/
  DiaryService.js   日记 CRUD、草稿、标签、迁移、缓存
  StorageService.js 本地存储封装（索引 + 单篇 key）
  ImageService.js   图片持久化（已接入编辑器）
utils/
  date.js           日期格式化
  id.js             生成唯一 ID
  validation.js     日记字段校验
  calendar.js       42 格月历算法（纯函数，可测试）
  statistics.js     连续天数、心情分布、周统计（纯函数，可测试）
  backup.js         备份字段清洗与结构校验（纯函数，可测试）
constants/
  config.js         存储 key、上限值、默认设置
custom-tab-bar/     自定义底部导航（5 项，其中「写日记」是动作项）
cloudfunctions/aiAssistant/  AI 云函数（密钥、每日配额在这里）
tests/              Node.js 单元测试（35 个）
```

**关键架构点：写日记页 `editor-form` 不是 tab 页。**

原因：tab 页只能用 `switchTab` 打开，**不能带 query 参数**，也无法用于「编辑指定 id 的日记」。所以把它做成普通页面，用 `wx.navigateTo` 打开：
- 新建：`/pages/editor-form/editor-form`
- 从日历新建：`/pages/editor-form/editor-form?date=2026-11-28`
- 编辑：`/pages/editor-form/editor-form?id=xxx`

底部导航里的「写日记」也不再是 `switchTab`，而是 `navigateTo`（见 3.9）。

---

## 2. 学习路线

| 阶段 | 内容 | 目标 |
|---|---|---|
| 第 1 天 | 常量 → StorageService → DiaryService → validation | 把数据层吃透，能画出日记从创建到落盘的完整链路 |
| 第 2 天 | 首页 index + 编辑器 editor-form | 理解 `setData`、事件绑定、`onLoad/onShow/onHide`、页面传参 |
| 第 3 天 | 日历 calendar | 手推 42 格循环，能白板画出来 |
| 第 4 天 | 统计 stats | 连续天数倒推逻辑，能写出伪代码 |
| 第 5 天 | 自定义 tabBar | 理解 `getCurrentPages()`、`switchTab` vs `navigateTo` |
| 第 6 天 | AI 云函数 + ai-chat | 能画出「前端 → 云函数 → DeepSeek → 结构化返回」链路 |
| 第 7 天 | 备份恢复 + 整体串讲 | 能讲清「导入幂等、不覆盖用户数据、坏文件防护」 |
| 第 8 天 | 存储 v2 + 测试 | 能讲清「为什么拆 key、怎么迁移、怎么用 node:test 测纯函数」 |

---

## 3. 核心代码 + 讲解

### 3.1 常量层

文件：[constants/config.js](https://github.com/fyue-duo/ReaBeanDiary/constants/config.js)

```js
const STORAGE_KEYS = {
  DATABASE: 'DIARY_DATABASE',
  SETTINGS: 'DIARY_SETTINGS',
  THEME: 'DIARY_THEME',
  DRAFT: 'DIARY_DRAFT'
};

const DATABASE_VERSION = 1;

const PAGE_SIZE = 10;

const MAX_IMAGES = 9;

const MAX_IMAGE_SIZE = 10 * 1024 * 1024;

const THEME = {
  LIGHT: 'light',
  DARK: 'dark',
  SYSTEM: 'system'
};

module.exports = {
  STORAGE_KEYS,
  DATABASE_VERSION,
  PAGE_SIZE,
  MAX_IMAGES,
  MAX_IMAGE_SIZE,
  THEME
};
```

**要能说：** 所有魔法值集中管理，改上限只改一处；`STORAGE_KEYS` 避免字符串 key 写错。
（`PAGE_SIZE`、`DATABASE_VERSION`、`THEME` 目前还没用上，属于预留。）

---

### 3.2 存储层 StorageService（v1 设计，最新见 3.15）

> ⚠️ 下面展示的是 v1 的单 key 设计，用于理解演进。当前代码已升级为 v2（索引 + 每篇日记独立 key），请以 **3.15** 为准。

文件：[services/StorageService.js](https://github.com/fyue-duo/ReaBeanDiary/services/StorageService.js)

```js
const { STORAGE_KEYS } = require('../constants/config');

const StorageService = {

  // 读取数据
  get(key, defaultValue = null) {
    try {
      const result = wx.getStorageSync(key);

      return result === '' || result === undefined
        ? defaultValue
        : result;

    } catch (error) {
      console.error('Storage读取失败:', error);
      return defaultValue;
    }
  },

  // 保存数据
  set(key, value) {
    try {
      wx.setStorageSync(key, value);
      return true;

    } catch (error) {
      console.error('Storage保存失败:', error);
      return false;
    }
  },

  // 删除指定数据
  remove(key) {
    try {
      wx.removeStorageSync(key);
      return true;

    } catch (error) {
      console.error('Storage删除失败:', error);
      return false;
    }
  },

  // 清空所有本地数据
  clear() {
    try {
      wx.clearStorageSync();
      return true;

    } catch (error) {
      console.error('Storage清空失败:', error);
      return false;
    }
  },

  // 获取存储空间信息
  getInfo() {
    try {
      return wx.getStorageInfoSync();

    } catch (error) {
      console.error('获取存储信息失败:', error);
      return null;
    }
  },

  // 获取完整数据库
  getDatabase() {
    return this.get(STORAGE_KEYS.DATABASE, {
      version: 1,
      diaries: [],
      drafts: [],
      tags: [],
      settings: {
        theme: 'light',
        reminderEnabled: false,
        reminderTime: '21:00',
        cloudSyncEnabled: false
      }
    });
  },

  // 保存完整数据库
  saveDatabase(database) {
    return this.set(STORAGE_KEYS.DATABASE, database);
  }
};

module.exports = StorageService;
```

**要能说：**

- `get` 为什么把 `''` 也当作空？——`wx.getStorageSync` 在 key 不存在时返回 `''`，不判会拿到脏值。
- 为什么方法返回布尔值而不是抛异常？——调用方只关心成功与否，失败已记录日志。
- 整个 App 只有一个"数据库" key，`diaries / drafts / tags / settings` 都在里面。
- **这也是当前的容量瓶颈**：微信单 key 上限 1MB，日记多了会写失败（见第 5 节）。

---

### 3.3 业务层 DiaryService（★核心，v1 设计，最新见 3.15）

> ⚠️ 下面是 v1 实现（所有日记存在一个 key）。当前代码已升级为 v2，请以 **3.15** 为准；这里保留是为了理解「为什么要拆」。

文件：[services/DiaryService.js](https://github.com/fyue-duo/ReaBeanDiary/services/DiaryService.js)

```js
const StorageService = require('./StorageService');
const { createId } = require('../utils/id');
const { validateDiary } = require('../utils/validation');

const DiaryService = {

  // 获取所有日记
  getAll() {
    const db = StorageService.getDatabase();

    return (db.diaries || []).sort((a, b) => {
      if (a.isPinned !== b.isPinned) {
        return Number(b.isPinned) - Number(a.isPinned);
      }

      return b.createdAt - a.createdAt;
    });
  },

  // 根据 ID 获取日记
  getById(id) {
    return this.getAll().find(item => item.id === id) || null;
  },

  // 新建日记
  create(data) {
    const now = Date.now();

    // 优先使用日历传入的日期，没有传入则使用当前时间
    const createdAt = data && Number.isFinite(data.createdAt)
      ? data.createdAt
      : now;

    const diary = {
      title: '',
      content: '',
      mood: '',
      weather: '',
      tags: [],
      images: [],
      location: '',
      isPrivate: true,
      isPinned: false,
      ...data,

      // 保证每篇新日记都有独立 ID
      id: createId(),

      // 使用用户选择的日期
      createdAt: createdAt,

      // 更新时间仍然使用当前时间
      updatedAt: now
    };

    const validation = validateDiary(diary);

    if (!validation.valid) {
      return {
        success: false,
        message: validation.message
      };
    }

    const db = StorageService.getDatabase();

    db.diaries.push(diary);

    if (!StorageService.saveDatabase(db)) {
      return {
        success: false,
        message: '保存失败，请检查本地存储空间'
      };
    }

    return {
      success: true,
      data: diary
    };
  },

  // 编辑日记
  update(id, data) {
    const db = StorageService.getDatabase();

    const index = db.diaries.findIndex(
      item => item.id === id
    );

    if (index === -1) {
      return {
        success: false,
        message: '日记不存在'
      };
    }

    const diary = {
      ...db.diaries[index],
      ...data,
      id,
      // 编辑时保留原来的创建日期
      createdAt: db.diaries[index].createdAt,
      updatedAt: Date.now()
    };

    const validation = validateDiary(diary);

    if (!validation.valid) {
      return {
        success: false,
        message: validation.message
      };
    }

    db.diaries[index] = diary;

    if (!StorageService.saveDatabase(db)) {
      return {
        success: false,
        message: '更新失败'
      };
    }

    return {
      success: true,
      data: diary
    };
  },

  // 删除日记
  delete(id) {
    const db = StorageService.getDatabase();

    const target = db.diaries.find(
      item => item.id === id
    );

    if (!target) {
      return {
        success: false,
        message: '日记不存在'
      };
    }

    db.diaries = db.diaries.filter(
      item => item.id !== id
    );

    if (!StorageService.saveDatabase(db)) {
      return {
        success: false,
        message: '删除失败'
      };
    }

    return {
      success: true,
      data: target
    };
  },

  // 保存草稿
  saveDraft(data) {
    const db = StorageService.getDatabase();

    const draft = {
      ...data,
      savedAt: Date.now()
    };

    db.drafts = [draft];

    return StorageService.saveDatabase(db);
  },

  // 获取草稿
  getDraft() {
    const db = StorageService.getDatabase();

    return db.drafts && db.drafts.length
      ? db.drafts[0]
      : null;
  },

  // 删除草稿
  clearDraft() {
    const db = StorageService.getDatabase();

    db.drafts = [];

    return StorageService.saveDatabase(db);
  },

  // 添加标签
  addTag(tag) {
    const db = StorageService.getDatabase();

    const value = String(tag || '').trim();

    if (!value) return false;

    if (!db.tags.includes(value)) {
      db.tags.push(value);
    }

    return StorageService.saveDatabase(db);
  },

  // 获取标签
  getTags() {
    const db = StorageService.getDatabase();
    return db.tags || [];
  },

  // 清空所有日记
  clearAll() {
    const db = StorageService.getDatabase();

    db.diaries = [];
    db.drafts = [];

    return StorageService.saveDatabase(db);
  }
};

module.exports = DiaryService;
```

**必须能讲清的点：**

1. **`getAll()` 的排序**：先按 `isPinned` 排（置顶靠前），再按 `createdAt` 倒序。`Number(b.isPinned) - Number(a.isPinned)` 把布尔转成 0/1 比较。
2. **`create()` 的对象字面量顺序**：默认值 → `...data` 覆盖 → 再显式覆盖 `id / createdAt / updatedAt`。**后写的属性会覆盖前面的同名列**，保证即使调用方传了 id 或 createdAt，也会被规范化。
   > 旧版这里 `id: createId()` 写了两遍，已删除多余的一处。
3. **`update()` 为什么保留原 `createdAt`**：创建日期是"这篇日记属于哪一天"的语义，编辑内容不应该改变它；`updatedAt` 才是修改时间。
4. **统一返回 `{ success, message, data }`**：页面只判断 `result.success`。
5. **先校验再落盘**：`validateDiary` 不通过就直接返回，不碰存储。

**面试可能会追问：** "如果两篇日记 ID 重复了怎么办？" —— `createId()` 用时间戳 + 随机数，碰撞概率极低；恢复备份时会用 Set 去重（见 3.12）。

---

### 3.4 校验与 ID

文件：[utils/validation.js](https://github.com/fyue-duo/ReaBeanDiary/utils/validation.js)

```js
function validateDiary(diary) {
  if (!diary) {
    return {
      valid: false,
      message: '日记数据不能为空'
    };
  }

  if (
    !diary.title ||
    !diary.title.trim()
  ) {
    if (
      !diary.content ||
      !diary.content.trim()
    ) {
      return {
        valid: false,
        message: '请至少填写标题或正文'
      };
    }
  }

  if (diary.title && diary.title.length > 100) {
    return {
      valid: false,
      message: '标题不能超过100个字符'
    };
  }

  if (diary.content && diary.content.length > 20000) {
    return {
      valid: false,
      message: '正文不能超过20000个字符'
    };
  }

  if (
    Array.isArray(diary.images) &&
    diary.images.length > 9
  ) {
    return {
      valid: false,
      message: '最多添加9张图片'
    };
  }

  return {
    valid: true,
    message: ''
  };
}

module.exports = {
  validateDiary
};
```

文件：[utils/id.js](https://github.com/fyue-duo/ReaBeanDiary/utils/id.js)

```js
function createId() {
  return 'diary_' +
    Date.now().toString(36) +
    '_' +
    Math.random().toString(36).substring(2, 10);
}

module.exports = {
  createId
};
```

**要能说：** `Date.now().toString(36)` 把时间戳转 36 进制缩短；加随机后缀降低同一毫秒内碰撞概率；带前缀方便调试。

> **注意**：编辑器 WXML 里的 `maxlength` 现在已与这里对齐（标题 100、正文 20000）。

---

### 3.5 首页：加载与搜索筛选

文件：[pages/index/index.js](https://github.com/fyue-duo/ReaBeanDiary/pages/index/index.js)

#### 加载日记

```js
  // 读取全部日记
  loadDiaries() {
    try {
      const diaries = DiaryService.getAll() || [];
      const now = new Date();

      const todayStart = new Date(
        now.getFullYear(),
        now.getMonth(),
        now.getDate()
      ).getTime();

      const tomorrowStart = todayStart + 24 * 60 * 60 * 1000;

      const todayCount = diaries.filter(item => {
        return item.createdAt >= todayStart &&
          item.createdAt < tomorrowStart;
      }).length;

      const formattedDiaries = diaries.map(item => {
        return {
          ...item,
          displayDate: this.formatDiaryDate(item.createdAt),
          displayTime: this.formatDiaryTime(item.createdAt),
          preview: this.getPreview(item.content),
          moodEmoji: this.getMoodEmoji(item.mood),
          imageCount: Array.isArray(item.images) ? item.images.length : 0,
          tags: Array.isArray(item.tags) ? item.tags : []
        };
      });

      this.setData({
        diaries: formattedDiaries,
        totalCount: formattedDiaries.length,
        todayCount,
        hasDiaries: formattedDiaries.length > 0
      });

      this.applyFilter();
    } catch (error) {
      console.error('读取日记失败：', error);

      this.setData({
        diaries: [],
        displayDiaries: [],
        totalCount: 0,
        todayCount: 0,
        hasDiaries: false
      });

      wx.showToast({
        title: '读取日记失败',
        icon: 'none'
      });
    }
  },
```

#### 搜索 + 筛选

```js
  // 执行搜索和筛选
  applyFilter() {
    const keyword = (this.data.searchKeyword || '')
      .trim()
      .toLowerCase();

    let result = this.data.diaries.slice();

    if (this.data.currentFilter === 'pinned') {
      result = result.filter(item => item.isPinned);
    }

    if (keyword) {
      result = result.filter(item => {
        const title = String(item.title || '').toLowerCase();
        const content = String(item.content || '').toLowerCase();
        const tags = (item.tags || []).join(' ').toLowerCase();

        return title.includes(keyword) ||
          content.includes(keyword) ||
          tags.includes(keyword);
      });
    }

    this.setData({
      displayDiaries: result
    });
  },
```

#### 新建入口（本次已改）

```js
  // 新建日记
  createDiary() {
    wx.navigateTo({
      url: '/pages/editor-form/editor-form'
    });
  },
```

**要能说：**

- 为什么 `applyFilter` 基于 `this.data.diaries`？——先把原始数据加工成"带展示字段"的数组，再在内存里筛选，避免重复读存储。
- 搜索前统一 `trim().toLowerCase()`，实现大小写不敏感 + 忽略首尾空格。
- 标签筛选用 `join(' ')` 拼成字符串再 `includes`，简单有效。

---

### 3.6 编辑器：唯一入口 editor-form（★本次重构）

文件：[pages/editor-form/editor-form.js](https://github.com/fyue-duo/ReaBeanDiary/pages/editor-form/editor-form.js)

> 旧版有 `pages/editor` 和 `pages/editor-form` 两份几乎相同的代码，现在已合并为 `editor-form` 一份。

#### 日期工具

```js
const { formatDate } = require('../../utils/date');

// 日期字符串（YYYY-MM-DD）转时间戳
// 用中午 12:00，避免时区/夏令时导致日期串位
function dateToTimestamp(dateString) {
  if (!dateString || !/^\d{4}-\d{2}-\d{2}$/.test(dateString)) {
    return Date.now();
  }

  const parts = dateString.split('-');

  return new Date(
    Number(parts[0]),
    Number(parts[1]) - 1,
    Number(parts[2]),
    12, 0, 0
  ).getTime();
}
```

**为什么用 12:00 而不是 0 点？** —— 加分细节。`new Date(y, m, d, 0, 0, 0)` 在部分时区/夏令时切换日会落到前一天 23 点，导致"日期串位"；中午 12 点留出 12 小时缓冲。另外 `getMonth()` 从 0 开始，所以 `parts[1] - 1`。

#### onLoad：同时支持「新建」和「编辑」

```js
  onLoad(options) {
    const today = formatDate(new Date());
    const dateFromCalendar =
      options && /^\d{4}-\d{2}-\d{2}$/.test(options.date || '')
        ? options.date
        : '';

    this.setData({
      diaryDate: dateFromCalendar || today
    });

    // 编辑已有日记
    if (options && options.id) {
      this.loadDiary(options.id);
      return;
    }

    // 有日历日期时，不覆盖草稿里的旧日期
    this.loadDraft(!dateFromCalendar);
  },
```

**要能说：**

- `options.id` 来自详情页 `navigateTo('...?id=xxx')`，走编辑模式。
- `options.date` 来自日历页 `navigateTo('...?date=YYYY-MM-DD')`，指定日记归属日期。
- **`navigateTo` 支持 query 参数**，所以不需要再用 Storage 中转（旧版用 `setStorageSync` + `onShow` 读取，已简化掉）。
- 从日历新建时，不让草稿里的旧日期覆盖用户刚选的日期。

#### 加载已有日记 / 草稿

```js
  loadDiary(id) {
    const diary = DiaryService.getById(id);

    if (!diary) {
      wx.showToast({
        title: '没有找到这篇日记',
        icon: 'none'
      });
      return;
    }

    this.setData({
      id: diary.id,
      title: diary.title || '',
      content: diary.content || '',
      mood: diary.mood || '',
      weather: diary.weather || '',
      tags: Array.isArray(diary.tags) ? diary.tags : [],
      // 编辑时保留原有图片，避免保存一次就清空
      images: Array.isArray(diary.images) ? diary.images : [],
      isPrivate: diary.isPrivate !== false,
      isPinned: !!diary.isPinned,
      isEdit: true,
      diaryDate: formatDate(new Date(diary.createdAt))
    });
  },

  loadDraft(useDraftDate = true) {
    const draft = DiaryService.getDraft();

    if (!draft) return;

    this.setData({
      title: draft.title || '',
      content: draft.content || '',
      mood: draft.mood || '',
      weather: draft.weather || '',
      tags: Array.isArray(draft.tags) ? draft.tags : [],
      images: Array.isArray(draft.images) ? draft.images : [],
      isPrivate: draft.isPrivate !== false,
      diaryDate: useDraftDate && draft.diaryDate
        ? draft.diaryDate
        : this.data.diaryDate
    });
  },
```

#### 保存 + 复位

```js
  saveDiary() {
    const {
      id,
      title,
      content,
      mood,
      weather,
      tags,
      images,
      isPrivate,
      isPinned,
      diaryDate
    } = this.data;

    if (!title.trim() && !content.trim()) {
      wx.showToast({
        title: '先写点内容再保存吧',
        icon: 'none'
      });
      return;
    }

    const saveDate = diaryDate || formatDate(new Date());

    const diaryData = {
      title: title.trim() || '无标题日记',
      content: content.trim(),
      mood,
      weather,
      tags,
      images,
      location: '',
      isPrivate,
      isPinned,
      createdAt: dateToTimestamp(saveDate)
    };

    let result;

    if (id) {
      result = DiaryService.update(id, diaryData);
    } else {
      result = DiaryService.create(diaryData);
    }

    if (!result || !result.success) {
      wx.showToast({
        title: (result && result.message) || '保存失败',
        icon: 'none'
      });
      return;
    }

    DiaryService.clearDraft();

    wx.showToast({
      title: '已保存到 ' + saveDate,
      icon: 'success'
    });

    setTimeout(() => {
      // 保存成功后重置表单，避免返回时残留上一篇内容
      this.resetForm();

      wx.navigateBack({
        delta: 1,
        fail: () => {
          wx.switchTab({
            url: '/pages/calendar/calendar'
          });
        }
      });
    }, 500);
  },

  resetForm() {
    this.setData({
      id: '',
      title: '',
      content: '',
      mood: '',
      weather: '',
      tags: [],
      tagInput: '',
      images: [],
      isPrivate: true,
      isPinned: false,
      isEdit: false,
      diaryDate: formatDate(new Date())
    });
  },
```

**要能说：**

- 通过 `id` 是否存在区分「新建 / 编辑」，复用同一个页面。
- `DiaryService.update` 内部会保留原 `createdAt`，所以这里传 `createdAt` 不会改掉原日期。
- 保存成功后清草稿、复位表单，再 `navigateBack`。
- `setTimeout 500` 是为了让 Toast 显示出来再跳转。
- `navigateBack` 失败时兜底 `switchTab`（比如页面是直接打开的第一页）。

**面试可能会问：为什么写日记页不用 tab？**
答：tab 页只能用 `switchTab` 打开，不能带 query 参数，也没法传 `id` 进入编辑模式。把它做成普通页面后用 `navigateTo`，既能带 `date` 也能带 `id`，还能正常 `navigateBack` 回到来源页。

---

### 3.7 日历：42 格算法（★★核心）

文件：[pages/calendar/calendar.js](https://github.com/fyue-duo/ReaBeanDiary/pages/calendar/calendar.js)

#### 核心：`updateCalendar()`

```js
  updateCalendar() {
    const year = this.data.year;
    const month = this.data.month;
    const selectedDate = this.data.selectedDate;

    const diaries = DiaryService.getAll() || [];
    const diaryMap = {};

    diaries.forEach(diary => {
      if (!diary || !diary.createdAt) return;

      const date = new Date(diary.createdAt);

      if (isNaN(date.getTime())) return;

      const key = getDateKey(date);

      if (!diaryMap[key]) {
        diaryMap[key] = [];
      }

      diaryMap[key].push({
        ...diary,
        moodEmoji: getMoodEmoji(diary.mood),
        displayTitle: diary.title || '无标题日记'
      });
    });

    const firstDay = new Date(year, month - 1, 1);
    const firstWeekDay = (firstDay.getDay() + 6) % 7;
    const calendarDays = [];

    for (let i = 0; i < 42; i++) {
      const dayNumber = i - firstWeekDay + 1;
      const date = new Date(year, month - 1, dayNumber);
      const dateKey = getDateKey(date);

      const isCurrentMonth =
        date.getMonth() === month - 1;

      const dayDiaries = diaryMap[dateKey] || [];

      calendarDays.push({
        dateKey,
        day: date.getDate(),
        isCurrentMonth,
        isToday: dateKey === this.data.todayKey,
        isSelected: dateKey === selectedDate,
        hasDiary: dayDiaries.length > 0,
        diaryCount: dayDiaries.length,
        moodEmoji: dayDiaries.length
          ? getMoodEmoji(dayDiaries[0].mood)
          : ''
      });
    }

    const selectedDiaries = diaryMap[selectedDate] || [];
    const selectedParts = selectedDate.split('-');

    const selectedDateText =
      selectedParts[0] + '年' +
      Number(selectedParts[1]) + '月' +
      Number(selectedParts[2]) + '日';

    const monthDiaryCount = Object.keys(diaryMap)
      .filter(key => {
        return key.indexOf(
          year + '-' + padZero(month) + '-'
        ) === 0;
      })
      .reduce((total, key) => {
        return total + diaryMap[key].length;
      }, 0);

    this.setData({
      monthText: year + '年' + month + '月',
      calendarDays,
      selectedDateText,
      selectedDiaries,
      selectedDiaryCount: selectedDiaries.length,
      monthDiaryCount
    });
  },
```

#### 日期 key 生成

```js
function padZero(num) {
  return num < 10 ? '0' + num : String(num);
}

function getDateKey(date) {
  return date.getFullYear() + '-' +
    padZero(date.getMonth() + 1) + '-' +
    padZero(date.getDate());
}
```

#### 选中日期去写日记（本次已简化）

```js
  // 选择日期后去写日记
  goWrite() {
    const date = this.data.selectedDate;

    if (!date) {
      wx.showToast({
        title: '请先选择日期',
        icon: 'none'
      });
      return;
    }

    // navigateTo 支持 query 参数，直接把日期传给写日记页
    wx.navigateTo({
      url: '/pages/editor-form/editor-form?date=' +
        encodeURIComponent(date)
    });
  }
```

**必须能讲清的三步：**

1. **建 Map**：遍历日记，按 `YYYY-MM-DD` 分组到 `diaryMap`，查某天有几篇就是 O(1)。
2. **算第一格**：`firstWeekDay = (new Date(year, month-1, 1).getDay() + 6) % 7`。
   - JS 里周日是 `0`，周六是 `6`；中文日历习惯周一开头。
   - `+6) % 7` 把「周日=0」映射成「周日=6」，周一=0 … 周六=5。**这是全项目最值得手推的一行。**
3. **生成 42 格**：固定 `i` 从 0 到 41（6 行 × 7 列），`dayNumber = i - firstWeekDay + 1`。
   - `dayNumber <= 0` 时，`new Date(year, month-1, 0)` 会自动跳到上个月最后一天；
   - 超过本月天数会自动跳到下个月。
   - 利用 Date 构造函数的溢出归一化，不用自己写边界判断。

**面试可能会问：**

- 为什么固定 42 格？——保证 6 行高度一致，切换月份时页面不跳动。
- 怎么判断某天有日记？——`diaryMap[dateKey].length > 0`。
- 本月总篇数怎么算？——`Object.keys(diaryMap).filter(key => key.startsWith('YYYY-MM-'))` 再累加。

---

### 3.8 统计：连续打卡

文件：[pages/stats/stats.js](https://github.com/fyue-duo/ReaBeanDiary/pages/stats/stats.js)

```js
  loadStats() {
    const diaries = DiaryService.getAll() || [];

    const validDiaries = diaries.filter(item => item && item.createdAt);

    const now = new Date();
    const year = now.getFullYear();
    const month = now.getMonth();

    const monthCount = validDiaries.filter(item => {
      const date = new Date(item.createdAt);
      return date.getFullYear() === year &&
        date.getMonth() === month;
    }).length;

    const dateSet = new Set(
      validDiaries.map(item => {
        const date = new Date(item.createdAt);
        return `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
      })
    );

    let continuousDays = 0;
    const todayKey = `${year}-${month}-${now.getDate()}`;
    const yesterday = new Date(year, month, now.getDate() - 1);
    const yesterdayKey = `${yesterday.getFullYear()}-${yesterday.getMonth()}-${yesterday.getDate()}`;

    let checkDate = new Date(now);

    if (!dateSet.has(todayKey)) {
      if (dateSet.has(yesterdayKey)) {
        checkDate = yesterday;
      } else {
        checkDate = null;
      }
    }

    while (checkDate) {
      const key = `${checkDate.getFullYear()}-${checkDate.getMonth()}-${checkDate.getDate()}`;

      if (!dateSet.has(key)) break;

      continuousDays++;
      checkDate.setDate(checkDate.getDate() - 1);
    }
    // ... 后面是心情分布、周柱状统计和 setData
  }
```

**连续天数逻辑，必须能手推：**

1. 把所有日记日期归一化成 `Set`，同一日期写多篇只算一天。
2. 起点：
   - 今天有记录 → 从今天开始；
   - 今天没记录但昨天有 → 从昨天开始（**保护"今天还没打卡"的用户，避免连续天数归零**）；
   - 今天、昨天都没有 → 连续 0 天。
3. 从起点往前 `setDate(-1)` 逐天检查，在 Set 里就 +1，不在就 `break`。

**要能说：** 为什么用 `Set` 而不是数组 `includes`？——`Set.has` 平均 O(1)，数组 `includes` 是 O(n)，天数一多差距明显。

> 小问题：这里日期 key 是 `年-月-日`（月不补零），而日历页是 `YYYY-MM-DD`（补零）。各自内部一致所以不影响功能，但统一格式更好。

---

### 3.9 自定义底部导航 TabBar

文件：[custom-tab-bar/index.js](https://github.com/fyue-duo/ReaBeanDiary/custom-tab-bar/index.js)

```js
Component({
  data: {
    selected: 0,
    list: [
      {
        pagePath: "/pages/index/index",
        text: "首页",
        icon: "🏠"
      },
      {
        pagePath: "/pages/calendar/calendar",
        text: "日历",
        icon: "🗓️"
      },
      {
        pagePath: "/pages/editor-form/editor-form",
        text: "写日记",
        icon: "✏️",
        // 写日记不是 tab 页，用 navigateTo 打开，方便传参和返回
        isAction: true
      },
      {
        pagePath: "/pages/stats/stats",
        text: "统计",
        icon: "📊"
      },
      {
        pagePath: "/pages/settings/settings",
        text: "我的",
        icon: "🌷"
      }
    ]
  },

  lifetimes: {
    attached() {
      this.updateSelected();
    }
  },

  pageLifetimes: {
    show() {
      this.updateSelected();
    }
  },

  methods: {
    updateSelected() {
      const pages = getCurrentPages();

      if (!pages.length) return;

      const currentPage = pages[pages.length - 1];
      const currentPath = "/" + currentPage.route;

      const index = this.data.list.findIndex(
        item => item.pagePath === currentPath
      );

      if (index !== -1) {
        this.setData({
          selected: index
        });
      }
    },

    setSelected(index) {
      this.setData({
        selected: index
      });
    },

    onTabTap(e) {
      const index = Number(e.currentTarget.dataset.index);
      const item = this.data.list[index];

      if (!item) return;

      // 「写日记」不是 tab 页，用 navigateTo 打开
      if (item.isAction) {
        wx.navigateTo({
          url: item.pagePath,
          fail(err) {
            console.error("打开写日记页失败：", err);
          }
        });
        return;
      }

      if (index === this.data.selected) return;

      wx.switchTab({
        url: item.pagePath,
        fail(err) {
          console.error("底部导航跳转失败：", err);
        }
      });
    }
  }
});
```

**要能说：**

- `app.json` 里 `"custom": true` 表示用自定义 tabBar，界面由这个组件渲染。
- 自定义 tabBar 不会自动高亮，必须自己算：`getCurrentPages()` 取当前页面栈最后一页的 `route`，和 `list` 比对得到 `selected`。
- `lifetimes.attached` 在组件创建时执行，`pageLifetimes.show` 在所在页面显示时执行——两个都要，从其他页返回时高亮才正确。
- **动作项**：「写日记」不是 tab 页，所以走 `navigateTo`；其他项才走 `switchTab`。
- `app.json` 的 `tabBar.list` 只有 4 个 tab；组件自己的 `list` 有 5 项，多出来的「写日记」只是一个动作入口，这是常见写法。

---

### 3.10 AI 前端调用

文件：[pages/ai-chat/ai-chat.js](https://github.com/fyue-duo/ReaBeanDiary/pages/ai-chat/ai-chat.js)

```js
  async sendMessage() {
    const prompt = this.data.inputText.trim();

    if (!prompt || this.data.loading) {
      return;
    }

    if (!wx.cloud || !wx.cloud.callFunction) {
      wx.showToast({
        title: '云开发暂不可用',
        icon: 'none'
      });
      return;
    }

    const oldMessages = this.data.messages;

    const history = oldMessages
      .slice(-12)
      .map(item => ({
        role: item.role,
        content: item.content
      }));

    const userMessage = this.createMessage('user', prompt);

    this.setData({
      messages: [...oldMessages, userMessage],
      inputText: '',
      canSend: false,
      loading: true
    });

    try {
      const result = await wx.cloud.callFunction({
        name: 'aiAssistant',
        data: {
          action: 'chat',
          prompt,
          history,
          style: this.data.style
        }
      });

      const response = result.result || {};

      if (!response.success) {
        throw new Error(response.error || 'AI 暂时没有回应');
      }

      const assistantMessage = this.createMessage(
        'assistant',
        response.reply || '我在听，你可以继续和我说说。'
      );

      this.setData({
        messages: [...this.data.messages, assistantMessage]
      });

      this.saveHistory();

    } catch (error) {
      console.error('AI 聊天失败：', error);

      wx.showToast({
        title: error.message || '连接失败，请稍后重试',
        icon: 'none',
        duration: 2500
      });

    } finally {
      this.setData({
        loading: false
      });
    }
  },
```

**要能说：**

- `await wx.cloud.callFunction(...)` 拿到的是 `{ result }`，真正的返回值在 `result.result`。
- 只带最近 12 条历史，控制 token 成本、避免超长。
- `loading` 双保险：防重复点击 + UI 显示"正在输入"。
- `try/catch/finally`：无论成功失败都复位 `loading`。
- 聊天记录存本地 `wx.setStorageSync`，最多保留 100 条，`onHide/onUnload` 时落盘。

---

### 3.11 AI 云函数（★简历亮点）

文件：[cloudfunctions/aiAssistant/index.js](https://github.com/fyue-duo/ReaBeanDiary/cloudfunctions/aiAssistant/index.js)

#### 关键片段

```js
const apiKey = process.env.DEEPSEEK_API_KEY;

if (!apiKey) {
  return {
    success: false,
    error: '云函数没有配置 DeepSeek API Key'
  };
}

const prompt = String(event.prompt || event.message || '').trim();

if (!prompt) {
  return {
    success: false,
    error: '请先输入你想说的话'
  };
}

if (prompt.length > 3000) {
  return {
    success: false,
    error: '单次输入不能超过3000字'
  };
}
```

```js
// 保留最近12条聊天记录
const history = Array.isArray(event.history)
  ? event.history.slice(-12)
  : [];

const messages = [
  {
    role: 'system',
    content: systemPrompt
  }
];

history.forEach(item => {
  if (
    item &&
    ['user', 'assistant'].includes(item.role) &&
    typeof item.content === 'string' &&
    item.content.trim()
  ) {
    messages.push({
      role: item.role,
      content: item.content.slice(0, 3000)
    });
  }
});
```

```js
if (typeof fetch !== 'function') {
  return {
    success: false,
    error: '云函数运行时需要 Node 18 及以上（缺少 fetch）'
  };
}

const requestBody = {
  // 可用环境变量覆盖模型名；官方公开模型为 deepseek-chat / deepseek-reasoner
  model: process.env.DEEPSEEK_MODEL || 'deepseek-chat',
  messages,
  stream: false,
  max_tokens: 1500
};

if (action === 'analyze') {
  requestBody.response_format = {
    type: 'json_object'
  };
}
```

**必须能讲清的点：**

1. **密钥安全（最重要）**：`process.env.DEEPSEEK_API_KEY` 只在云函数运行环境里存在，前端代码和小程序包体里完全没有 key。这是"为什么用云函数而不是前端直连"的标准答案。
2. **Prompt 工程**：`getStylePrompt()` 根据用户选择拼接不同风格；system prompt 里写了角色、任务边界（不假装真人、不做诊断）、危机处理（自伤倾向引导求助）。
3. **上下文窗口**：`history.slice(-12)` 只保留最近 12 条，且逐条校验 `role` 白名单（只允许 `user / assistant`，防止注入 system 角色）和 `content` 类型/长度。
4. **结构化输出**：`analyze` 动作要求模型返回 JSON，并设置 `response_format: { type: 'json_object' }`；返回后再 `JSON.parse`，parse 失败有兜底。
5. **错误分层**：缺 key / 空输入 / 超长 / 上游非 2xx / 解析失败 / 未知异常，全部返回 `{ success: false, error }`。
6. **模型名可配置**：默认 `deepseek-chat`，可用 `DEEPSEEK_MODEL` 覆盖。
7. **运行时要求**：[package.json](https://github.com/fyue-duo/ReaBeanDiary/cloudfunctions/aiAssistant/package.json) 已声明 `"engines": { "node": ">=18" }`，因为代码依赖全局 `fetch`。

**面试可能会追问：**

- "为什么不直接在小程序里调 DeepSeek？" —— 密钥不能下发；云函数可做统一输入校验、限流、日志。
- "怎么防止用户注入 prompt？" —— 输入长度限制、历史 role 白名单、system prompt 与用户消息分离；完全防注入很难，这里做的是基础防护。
- "JSON 输出一定可靠吗？" —— 不一定，所以有 `JSON.parse` 的 try/catch。

---

### 3.12 备份与恢复（加分项，本次已加固）

文件：[pages/settings/settings.js](https://github.com/fyue-duo/ReaBeanDiary/pages/settings/settings.js)

#### 顶部：字段清洗 + 上限

```js
const MAX_BACKUP_FILE_SIZE = 10 * 1024 * 1024;
const MAX_BACKUP_DIARIES = 10000;

function isValidTimestamp(value) {
  return typeof value === 'number' &&
    Number.isFinite(value) &&
    value > 0;
}

// 只保留已知字段，避免坏备份污染本地数据
function sanitizeDiary(raw) {
  if (!raw || typeof raw !== 'object') return null;

  if (typeof raw.id !== 'string' || !raw.id.trim()) return null;

  if (!isValidTimestamp(raw.createdAt)) return null;

  return {
    id: raw.id.trim(),
    title: typeof raw.title === 'string' ? raw.title.slice(0, 100) : '',
    content: typeof raw.content === 'string'
      ? raw.content.slice(0, 20000)
      : '',
    mood: typeof raw.mood === 'string' ? raw.mood : '',
    weather: typeof raw.weather === 'string' ? raw.weather : '',
    tags: Array.isArray(raw.tags)
      ? raw.tags
        .filter(tag => typeof tag === 'string' && tag.trim())
        .slice(0, 50)
      : [],
    images: Array.isArray(raw.images)
      ? raw.images.filter(path => typeof path === 'string')
      : [],
    location: typeof raw.location === 'string' ? raw.location : '',
    isPrivate: raw.isPrivate !== false,
    isPinned: !!raw.isPinned,
    createdAt: raw.createdAt,
    updatedAt: isValidTimestamp(raw.updatedAt)
      ? raw.updatedAt
      : raw.createdAt
  };
}
```

#### 创建备份：先删旧文件

```js
const fs = wx.getFileSystemManager();

// 删除上一次的备份文件，避免本地文件无限累积
const oldBackupPath = wx.getStorageSync('diary_latest_backup_path');

if (
  oldBackupPath &&
  oldBackupPath.indexOf(wx.env.USER_DATA_PATH) === 0
) {
  try {
    fs.unlinkSync(oldBackupPath);
  } catch (error) {
    // 旧文件可能已经不存在，忽略
  }
}

fs.writeFile({
  filePath,
  data: content,
  encoding: 'utf8',
  success: () => {
    wx.setStorageSync('diary_latest_backup_path', filePath);
    wx.setStorageSync('diary_latest_backup_name', fileName);
    // ...
  }
});
```

#### 导入：大小、条数、字段三重校验

```js
const file = fileRes.tempFiles[0];

if (file.size > MAX_BACKUP_FILE_SIZE) {
  wx.showModal({
    title: '备份文件过大',
    content: '备份文件超过 10MB，无法导入。',
    showCancel: false
  });
  return;
}
```

```js
const importedDiaries = backup.database.diaries;

if (importedDiaries.length > MAX_BACKUP_DIARIES) {
  wx.showModal({
    title: '备份数据过多',
    content: '一次最多恢复 ' + MAX_BACKUP_DIARIES + ' 篇日记。',
    showCancel: false
  });
  return;
}

const sanitizedDiaries = importedDiaries.map(sanitizeDiary);

if (sanitizedDiaries.some(item => !item)) {
  wx.showModal({
    title: '备份数据异常',
    content: '备份中存在无效的日记记录，为保护现有数据，本次没有导入任何内容。',
    showCancel: false
  });
  return;
}
```

#### 合并：按 ID 去重

```js
const existingIds = new Set(
  current.diaries.map(item => item.id)
);

let addedCount = 0;

sanitizedDiaries.forEach(item => {
  if (!existingIds.has(item.id)) {
    current.diaries.push(item);
    existingIds.add(item.id);
    addedCount++;
  }
});
```

**要能说：**

- 导出用 `JSON.parse(JSON.stringify(db))` 深拷贝，避免影响内存中的原对象。
- 备份文件写在 `wx.env.USER_DATA_PATH`，再通过 `wx.shareFileMessage` 分享到微信。
- 导入是**分层校验**：文件大小 → JSON 结构 → 条数 → 每条记录 → 用户确认 → 才写存储。任何一层失败都不动现有数据。
- 合并是**幂等**的：用 `Set` 存已有 ID，已存在就跳过。重复导入同一个备份不会产生重复日记。
- 策略上**只增不改**：保留本机草稿和设置，不被备份覆盖。
- 本次新增的 `sanitizeDiary` 解决了一个真实风险：坏备份可能塞进错误类型、超长文本，污染排序和统计。

**面试话术：**「恢复是幂等的，重复导入不会产生重复数据，也不会清空用户已有内容；导入前会对每条记录做字段白名单清洗。」

---

### 3.13 图片持久化（已接入编辑器）

文件：[services/ImageService.js](https://github.com/fyue-duo/ReaBeanDiary/services/ImageService.js)

```js
  // 将临时图片复制到持久化目录
  saveImage(tempPath) {
    return new Promise((resolve, reject) => {
      const fs = wx.getFileSystemManager();

      const extension = tempPath.match(/\.[^./]+$/);
      const suffix = extension ? extension[0] : '.jpg';

      const targetPath =
        `${wx.env.USER_DATA_PATH}/diary_${Date.now()}_${Math.random().toString(36).slice(2, 8)}${suffix}`;

      fs.copyFile({
        srcPath: tempPath,
        destPath: targetPath,

        success() {
          resolve(targetPath);
        },

        fail(error) {
          reject(error);
        }
      });
    });
  },
```

**要能说：** `wx.chooseMedia` 返回的 `tempFilePath` 是临时路径，重启小程序后会失效，所以必须 `copyFile` 到 `wx.env.USER_DATA_PATH` 才能长期访问。删除前要判断路径是否在用户目录下，防止误删。

> 现在编辑器已接入图片选择 / 预览 / 删除；保存成功后只删除用户移除掉的旧图片文件，避免误删还没保存的改动。详见 **3.16**。

---

### 3.14 App 启动流程

文件：[app.js](https://github.com/fyue-duo/ReaBeanDiary/app.js)

```js
const DiaryService = require('./services/DiaryService');

App({
  globalData: {
    theme: 'light',
    systemInfo: null
  },

  onLaunch() {
    // 初始化微信云开发
    if (!wx.cloud) {
      console.error('当前微信基础库不支持云开发');
    } else {
      wx.cloud.init({
        env: 'cloud1-d9ga5k3us3e99835f',
        traceUser: true
      });
    }

    this.initSystemInfo();
    this.initDatabase();
    this.initTheme();
  },

  initSystemInfo() {
    try {
      this.globalData.systemInfo = wx.getSystemInfoSync();
    } catch (error) {
      console.error('获取系统信息失败', error);
    }
  },

  initDatabase() {
    try {
      // 首次启动或旧版数据升级：迁移到「索引 + 每篇日记一个 key」
      DiaryService.ensureMigrated();
    } catch (error) {
      console.error('数据库初始化失败', error);
    }
  },

  initTheme() {
    const settings = DiaryService.getSettings();

    this.globalData.theme =
      settings && settings.theme ? settings.theme : 'light';
  }
});
```

**要能说：**

- `onLaunch` 是全局只执行一次的生命周期，适合做初始化。
- 云开发 `wx.cloud.init` 必须在使用 `callFunction` 之前调用。
- `initDatabase` 现在调用 `DiaryService.ensureMigrated()`：首次启动建空索引，旧数据自动迁移；迁移失败会保留旧数据，下次重试。
- 主题从 `DiaryService.getSettings()` 读，数据源统一到 v2 索引。

---

### 3.15 存储 v2：索引 + 每篇日记独立 key（★本轮核心）

文件：[services/DiaryService.js](https://github.com/fyue-duo/ReaBeanDiary/services/DiaryService.js)、[services/StorageService.js](https://github.com/fyue-duo/ReaBeanDiary/services/StorageService.js)

**为什么改？**

v1 把所有日记塞进 `DIARY_DATABASE` 一个 key。微信单个 key 上限 **1MB**；5000 字正文约 15KB，约 60 篇长文就会写失败，用户会看到「保存失败」。

**v2 结构：**

- `DIARY_INDEX_V2`：`{ version: 2, ids: [], drafts: [], tags: [], settings: {} }`
- `DIARY_ITEM_<id>`：每篇日记完整对象
- `DIARY_MIGRATION_V2`：迁移完成标记
- 旧 `DIARY_DATABASE`：只用于迁移，迁移成功后删除

#### 迁移（幂等）

```js
function ensureMigrated() {
  if (migrationChecked) return;

  if (StorageService.getMigrationFlag()) {
    migrationChecked = true;
    return;
  }

  const existingIndex = StorageService.getIndex();

  if (existingIndex && Array.isArray(existingIndex.ids)) {
    // 上次迁移可能写到一半，用旧数据补齐缺失的日记和索引
    const legacy = StorageService.getLegacyDatabase();

    if (legacy && Array.isArray(legacy.diaries)) {
      const ids = new Set(existingIndex.ids);
      let changed = false;

      legacy.diaries.forEach(diary => {
        if (!diary || typeof diary.id !== 'string' || !diary.id) return;

        if (!StorageService.getItem(diary.id)) {
          StorageService.saveItem(diary.id, diary);
        }

        if (!ids.has(diary.id)) {
          ids.add(diary.id);
          changed = true;
        }
      });

      if (changed) {
        existingIndex.ids = Array.from(ids);
        StorageService.saveIndex(existingIndex);
      }
    }

    StorageService.setMigrationFlag();
    StorageService.removeLegacyDatabase();
    migrationChecked = true;
    invalidateCache();
    return;
  }

  const legacy = StorageService.getLegacyDatabase();
  const legacyDiaries = legacy && Array.isArray(legacy.diaries)
    ? legacy.diaries
    : [];

  const ids = [];

  legacyDiaries.forEach(diary => {
    if (!diary || typeof diary.id !== 'string' || !diary.id) return;

    if (StorageService.saveItem(diary.id, diary)) {
      ids.push(diary.id);
    }
  });

  const index = {
    version: 2,
    ids,
    drafts: legacy && Array.isArray(legacy.drafts) ? legacy.drafts : [],
    tags: legacy && Array.isArray(legacy.tags) ? legacy.tags : [],
    settings: (legacy && legacy.settings) || { ...DEFAULT_SETTINGS }
  };

  if (!StorageService.saveIndex(index)) {
    // 索引写失败时保留旧数据，下次启动重试
    return;
  }

  StorageService.setMigrationFlag();
  StorageService.removeLegacyDatabase();
  migrationChecked = true;
  invalidateCache();
}
```

#### 带缓存的全量读取

```js
getAll() {
  if (diaryCache) return diaryCache.slice();

  const index = readIndex();
  const diaries = [];

  index.ids.forEach(id => {
    const diary = StorageService.getItem(id);

    if (diary && diary.id) {
      diaries.push(diary);
    }
  });

  diaries.sort((a, b) => {
    if (a.isPinned !== b.isPinned) {
      return Number(b.isPinned) - Number(a.isPinned);
    }

    return b.createdAt - a.createdAt;
  });

  diaryCache = diaries;
  return diaries.slice();
}
```

#### 按 ID 去重导入（备份恢复用）

```js
importDiaries(diaries) {
  ensureMigrated();

  const index = readIndex();
  const existing = new Set(index.ids);

  let added = 0;
  let failed = 0;

  diaries.forEach(diary => {
    if (
      !diary ||
      typeof diary.id !== 'string' ||
      !diary.id
    ) {
      return;
    }

    if (existing.has(diary.id)) return;

    if (!StorageService.saveItem(diary.id, diary)) {
      failed++;
      return;
    }

    index.ids.push(diary.id);
    existing.add(diary.id);
    added++;
  });

  if (added > 0 && !writeIndex(index)) {
    failed += added;
    added = 0;
  }

  if (added > 0) {
    invalidateCache();
  }

  return { added, failed };
}
```

**要能说：**

- 迁移顺序：**写每篇日记 → 写索引 → 写完成标记 → 删旧 key**。任何一步失败都不会先删旧数据。
- 迁移幂等：重复执行只会补齐缺失项，不会重复写入。
- 缓存：`getAll` 缓存结果，任何写操作后 `invalidateCache()`。
- 权衡：`getAll` 第一次要读 N 个 key，比单 key 慢；用内存缓存抵消，换来了容量上限。
- 备份恢复调用 `importDiaries`，天然按 ID 去重，返回 `{ added, failed }`。

---

### 3.16 图片功能（已接入编辑器）

文件：[pages/editor-form/editor-form.js](https://github.com/fyue-duo/ReaBeanDiary/pages/editor-form/editor-form.js)

```js
  async chooseImages() {
    try {
      const paths = await ImageService.chooseImages(this.data.images);

      this.setData({
        images: [...this.data.images, ...paths]
      });
    } catch (error) {
      wx.showToast({
        title: error.message || '选择图片失败',
        icon: 'none'
      });
    }
  },

  removeImage(e) {
    const index = Number(e.currentTarget.dataset.index);

    this.setData({
      images: ImageService.removeImage(this.data.images, index)
    });
  },

  previewImage(e) {
    const src = e.currentTarget.dataset.src;

    ImageService.preview(this.data.images, src);
  },

  // 保存成功后，删除用户移除掉的旧图片文件
  cleanupRemovedImages() {
    const kept = new Set(this.data.images || []);

    (this.data.originalImages || []).forEach(path => {
      if (!kept.has(path)) {
        ImageService.deleteImage(path);
      }
    });
  },
```

**要能说：**

- `loadDiary` 时把原图片存到 `originalImages`；保存成功后对比 `images`，只删除被移除的文件。
- **不在点击删除时立刻删文件**，否则用户取消编辑会丢图。
- 删除日记 / 清空日记时也会清理图片文件。
- 图片路径必须在 `wx.env.USER_DATA_PATH` 下，`deleteImage` 有前缀校验。

---

### 3.17 云函数每日配额

文件：[cloudfunctions/aiAssistant/index.js](https://github.com/fyue-duo/ReaBeanDiary/cloudfunctions/aiAssistant/index.js)

```js
const DAILY_LIMIT = Number(process.env.AI_DAILY_LIMIT) || 50;
const USAGE_COLLECTION = 'ai_usage';

// 北京时间日期（YYYY-MM-DD）
function getDateKey() {
  const now = new Date(Date.now() + 8 * 60 * 60 * 1000);
  return now.toISOString().slice(0, 10);
}

async function consumeQuota(openid) {
  const db = cloud.database();
  const date = getDateKey();
  const docId = `${openid}_${date}`;
  const collection = db.collection(USAGE_COLLECTION);

  try {
    let count = 0;

    try {
      const res = await collection.doc(docId).get();

      if (res && res.data) {
        count = Number(res.data.count) || 0;
      }
    } catch (error) {
      // 文档不存在，从 0 开始
    }

    if (count >= DAILY_LIMIT) {
      return {
        allowed: false,
        count,
        limit: DAILY_LIMIT
      };
    }

    await collection.doc(docId).set({
      data: {
        openid,
        date,
        count: count + 1,
        updatedAt: Date.now()
      }
    });

    return {
      allowed: true,
      count: count + 1,
      limit: DAILY_LIMIT
    };
  } catch (error) {
    // 集合不存在等异常时降级放行，避免影响主流程
    console.error('quota check failed:', error);

    return {
      allowed: true,
      degraded: true
    };
  }
}
```

调用位置：

```js
const { OPENID } = cloud.getWXContext();

if (!OPENID) {
  return {
    success: false,
    error: '无法识别用户身份，请稍后重试'
  };
}

const quota = await consumeQuota(OPENID);

if (!quota.allowed) {
  return {
    success: false,
    error: `今日 AI 使用次数已用完（${quota.limit} 次），明天再来吧～`
  };
}
```

**要能说：**

- openid 来自 `cloud.getWXContext()`，前端伪造不了。
- 用「openid + 北京日期」作为文档 ID，天然一天一条。
- 集合不存在时**降级放行**，避免因为漏建集合导致 AI 完全不可用。
- 并发下可能少计一两次，个人应用可接受；严格限流需要事务或原子自增。

> 部署时需要在云开发控制台创建集合 `ai_usage`；可选环境变量 `AI_DAILY_LIMIT` 调整次数。

---

### 3.18 单元测试（Node 内置 test runner）

文件：[tests/](https://github.com/fyue-duo/ReaBeanDiary/tests)

```js
const test = require('node:test');
const assert = require('node:assert/strict');

const { buildCalendarDays } = require('../utils/calendar');

test('buildCalendarDays returns 42 Monday-first cells', () => {
  const days = buildCalendarDays(2024, 2, '2024-02-10', '2024-02-01');

  assert.equal(days.length, 42);
  assert.equal(days[0].dateKey, '2024-01-29');
  assert.equal(days[3].dateKey, '2024-02-01');
  assert.equal(days.filter(day => day.isCurrentMonth).length, 29);
});
```

存储测试用内存 Map 模拟 `wx`：

```js
function setupStorage(initial = {}) {
  const store = new Map(Object.entries(initial));

  global.wx = {
    getStorageSync(key) {
      return store.has(key) ? store.get(key) : '';
    },
    setStorageSync(key, value) {
      store.set(key, value);
    },
    removeStorageSync(key) {
      store.delete(key);
    },
    clearStorageSync() {
      store.clear();
    }
  };

  return store;
}
```

运行：

```bash
npm test
```

**要能说：**

- 用 Node 18 自带的 `node:test`，不引入 Jest，零依赖。
- 纯函数（日期、日历、统计、校验、备份）直接测；存储逻辑用内存 Map 模拟 `wx`。
- 覆盖迁移：旧 `DIARY_DATABASE` → v2 索引 + 单篇 key，且重复迁移幂等。
- 覆盖 CRUD、置顶排序、导入去重、快照导出。

---

## 4. 简历上可以这样写

> - 基于微信原生小程序 + 云开发独立完成本地日记应用：数据层封装 `StorageService / DiaryService`，实现日记 CRUD、草稿、标签、置顶排序与输入校验。
> - 自研日历组件（42 格网格 + 日期聚合），支持按日 / 按月记录统计、连续打卡天数计算与心情分布图表。
> - 将本地存储从「单 key JSON」重构为「索引 + 每篇日记独立 key」，启动时幂等迁移旧数据，并用内存缓存降低多次读取开销。
> - 接入 DeepSeek 实现 AI 心情陪伴：云函数托管密钥，支持多风格 system prompt、最近 12 轮上下文、JSON 结构化心情报告与异常兜底。
> - 为 AI 云函数增加按 openid 的每日调用配额；图片支持选择、预览、删除与文件清理。
> - 实现本地 JSON 备份导出 / 微信分享与去重合并恢复，导入前做文件大小、条数、字段白名单校验，保证幂等且不覆盖用户现有数据。
> - 使用 Node 内置 `node:test` 编写 35 个单元测试，覆盖日历算法、连续打卡、备份清洗和存储迁移。

---

## 5. 清理进度：已完成 vs 待做

### 已完成（本轮）

| # | 内容 |
|---|---|
| 1 | 合并 `editor` / `editor-form`，现在是唯一的写日记/编辑页 |
| 2 | 删除 `pages/setting`、`components/navigation-bar` |
| 3 | 删除 `utils/search.js`、`utils/statistics.js`、`constants/mood.js`、`constants/weather.js` |
| 4 | 保存后重置表单 |
| 5 | 编辑时保留图片，不再清空 |
| 6 | 标题/正文 `maxlength` 与校验统一为 100 / 20000 |
| 7 | 「私密」文案改为「仅本机保存」，不再暗示加密 |
| 8 | 主题改从 `database.settings` 读取 |
| 9 | 删除英文 mood 统计的死代码，消除字典不一致 |
| 10 | 云函数：模型名可配置、`fetch` 缺失明确报错、Node 18 声明 |
| 11 | 备份文件先删旧再写新，避免无限累积 |
| 12 | 导入限制 10MB / 10000 篇，逐条字段清洗 |
| 13 | 修正 `wx:key="index"`（editor、detail） |
| 14 | 删除 `DiaryService.create` 里重复的 `id: createId()` |
| 15 | 日历传参改用 `navigateTo` query，去掉 Storage 中转 |
| 16 | 存储 v2：索引 + 每篇日记独立 key，启动时幂等迁移 |
| 17 | `getAll` 内存缓存，写操作后自动失效 |
| 18 | 图片选择 / 预览 / 删除，保存后清理被移除的文件 |
| 19 | 云函数按 openid 每日配额，集合缺失时降级放行 |
| 20 | 抽出 `utils/calendar.js`、`utils/statistics.js`、`utils/backup.js`，可单测 |
| 21 | 35 个 Node.js 单元测试 + `npm test` |
| 22 | `git init`、`.gitignore`、`README.md`，初始提交 |

### 仍可继续（下一轮）

**P1 继续优化**
- 首页分页（`PAGE_SIZE` 还没用上）、搜索防抖
- `getAll` 首次要读 N 个 key，可进一步做异步存储或分片索引

**P2 安全与合规**
- 上游错误脱敏、隐私政策 / 用户协议
- `sitemap.json` 限制索引
- 图片随备份一起导出

**P3 功能升级**
- 草稿自动保存、软删除 + 回收站
- 日历滑动切月、AI 流式输出
- 严格限流（事务 / 原子自增）

**P4 工程化**
- ESLint 脚本 + GitHub Actions 跑测试
- 截图和架构图补进 README

---

## 6. 面试自测题

先自己答，答不上来再回去看对应章节。

**架构 / 数据层**

1. 页面为什么不直接调 `wx.getStorageSync`？
2. `DiaryService.create` 里对象字面量的属性覆盖顺序是怎样的？为什么要这样写？
3. 编辑日记时为什么保留原 `createdAt`？
4. `createId` 怎么降低碰撞概率？
5. **写日记页为什么不做成 tab 页？** `navigateTo` 和 `switchTab` 的区别是什么？
6. 从日历跳到写日记页，日期是怎么传过去的？为什么不用 Storage？

**日历**

7. `(getDay() + 6) % 7` 这一行在做什么？
8. 为什么固定生成 42 个格子？
9. `new Date(year, month - 1, 0)` 会发生什么？
10. 怎么统计本月一共写了多少篇日记？

**统计**

11. 今天没写日记，连续天数应该从哪天开始算？为什么？
12. 为什么用 `Set` 而不是数组存日期？

**AI**

13. 为什么 AI 调用要经过云函数，而不是前端直连？
14. 怎么控制上下文长度和 token 成本？
15. `response_format: json_object` 的作用是什么？为什么还要 `try/catch JSON.parse`？
16. 云函数做了哪些输入校验？为什么要有 role 白名单？

**备份**

17. 备份文件为什么要先删旧的再写新的？
18. 备份恢复为什么是幂等的？怎么实现的？
19. `sanitizeDiary` 解决了什么风险？如果没它会怎样？
20. 导入时哪一层失败会动到现有数据？为什么？

**小程序基础**

21. 自定义 tabBar 怎么知道当前选中哪一项？
22. 自定义 tabBar 里的「动作项」和普通 tab 项有什么区别？
23. `onLoad / onShow / onHide / onUnload` 分别在什么时候触发？
24. 页面之间传参有哪几种方式？各自限制是什么？

**存储 v2 / 图片 / 限流 / 测试（本轮新增）**

25. 为什么要把单 key 拆成每篇日记一个 key？1MB 限制怎么算的？
26. 迁移顺序为什么是「写 item → 写 index → 写标记 → 删旧 key」？中断了怎么办？
27. 迁移怎么保证幂等？
28. `getAll` 为什么要加缓存？写操作后怎么失效？
29. 为什么删除图片不立刻删文件？`originalImages` 的作用是什么？
30. openid 从哪来？为什么前端伪造不了？
31. 为什么 `ai_usage` 集合不存在时要降级放行？
32. 没有微信环境，怎么测存储逻辑？
33. 为什么用 `node:test` 而不是 Jest？
34. 迁移过程中如果索引写失败，旧数据会怎样？

---

## 7. 建议的动手练习

1. 把日历的 42 格循环在纸上手推一遍（2024 年 2 月，注意闰年）。
2. 自己实现一版连续天数，不看源码，然后对比差异。
3. 把 `ai_usage` 的读-改-写改成原子自增，思考并发下怎么保证准确。
4. 把 `settings.js` 的备份恢复逻辑抽成 `BackupService`，并补测试。
5. 让图片随备份一起导出（提示：`readFile` 读成 base64，或打包成 zip）。
6. 给首页加分页 / 虚拟列表，比较 `getAll` 全量与分页的性能差异。
7. 用 GitHub Actions 跑 `npm test`。
8. 加软删除 + 回收站，思考删除后图片文件何时清理。
9. 把 `getAll` 的同步读取改成异步 `wx.getStorage`，比较首屏耗时。

---

*最后更新：2026-11-28 · 对应工程：红豆日记（ReaBeanDiary）*
