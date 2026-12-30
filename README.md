# 📚 同人本补货监控（GitHub 免费一键版）

**0 元 · 不绑银行卡 · 不用开电脑 · 不用敲代码**，3 分钟在手机/电脑网页上就能搭好自己的 24 小时蹲本子提醒！

- 支持站点：**虎穴（Toranoana）**、**BOOTH**（开箱即用，完全免费）；**Melonbooks / Fromagee**（需选配日本代理）。
- 通知方式：**iPhone Bark 强提醒**（穿透勿扰 + 连续响铃 30 秒 + 点通知直达商品页）。
- 检查频率：每 **5 分钟** 自动检查一次（有货时立刻推送，状态没变不打扰）。

---

## 🚀 小白 3 步上手教程

### 第 1 步：复制一份到你自己的 GitHub
1. 登录你的 GitHub 账号，点本页面右上角的 **`Fork`**（或 **`Use this template`**）按钮，创建一份属于你自己的仓库。
2. *(推荐)* 如果不想别人看到你在蹲哪本本子，可以在你新建好的仓库里点顶部 **`Settings`** → 拉到最底部 **`Change repository visibility`** 改成 **Private（私密）**（私密仓库每月免费 2,000 分钟，5 分钟查一次完全够用，绝不会扣钱）。

---

### 第 2 步：填上你的 Bark 手机推送密钥
1. 在你手机的 **Bark App** 里复制你的推送地址（长这样：`https://api.day.app/一串字母数字/`）。
2. 在你的 GitHub 仓库页面，依次点顶部 **`Settings`** → 左侧 **`Secrets and variables`** → **`Actions`** → 绿色按钮 **`New repository secret`**。
3. 填写：
   - **Name**：`BARK_KEY`（严格大写）
   - **Secret**：粘贴你刚复制的 Bark 推送地址（或只填那串密钥）
4. 点 **`Add secret`** 保存。

*(可选：如果你要蹲 **Melonbooks / Fromagee**，再新增一个 Secret，Name 填 `PROXY_URL`，Secret 填你的日本住宅代理链接 `http://用户名:密码@地址:端口`；只蹲虎穴和 BOOTH 不用填！)*

---

### 第 3 步：填入想蹲的本子链接 & 开启自动监控
1. 回到仓库首页，点开 **`books.txt`** → 点右上角 **铅笔图标（Edit）**。
2. 每行贴一本你想蹲的本子，格式：`书名备注 | 商品链接`（只贴链接也行），例如：
   ```text
   ParodyParty | https://ecs.toranoana.jp/joshi/ec/item/040031329184/
   想蹲的BOOTH本 | https://booth.pm/ja/items/8758979
   ```
3. 点右上角 **`Commit changes`** 保存。
4. 点顶部 **`Actions`** 标签页：
   - 如果提示启用 Workflows，点绿色按钮 **`I understand my workflows, go ahead and enable them`**；
   - 点左侧 **`蹲本子监控 (ToraWatch)`** → 点右侧 **`Run workflow`** → 勾选 **`顺便发一条测试推送到手机 Bark`** → 点绿色 **`Run workflow`**！
5. 等大约 15 秒，手机收到 Bark 响铃推送就代表全部成功啦！以后随时改 `books.txt` 就能增删监控的本子。

---

## ❓ 常见问题
- **真的完全免费吗？** 是的，GitHub Actions 不需要绑定银行卡，正常使用在免费额度内，永远不会扣费。
- **收到补货通知后还会一直刷屏吗？** 不会！只有从“缺货”变成“有现货/可预约”时才推送一次，买完记得去 `books.txt` 里把那一行删掉或前面加 `#` 注释掉就行。
- **能帮我自动下单吗？** 本项目**仅做库存监控与强提醒**，不碰账号密码也不自动扣款，安全无封号风险。
