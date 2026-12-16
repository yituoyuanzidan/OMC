# OMC 启动器

一个基于 Python + PySide6 的现代风格《我的世界》Java 版启动器，界面简洁，支持离线与微软正版登录。

## 功能

- 离线登录：自定义玩家名，自动生成离线 UUID
- 正版登录：微软 OAuth 授权，自动获取正版账号，支持令牌刷新与保存
- 版本管理：自动拉取官方全部版本，按「正式版 / 快照版 / 远古版」分组切换，按发布时间倒序
- 完整安装：自动下载主程序、依赖库、natives 本地库、资源文件 assets，带大小与 SHA1 校验、断点续传、并发下载
- 启动前自检：依赖 / natives / 资源缺失会先自动补齐，Java 按版本要求精确匹配
- 下载源：官方源（默认）与 BMCL 镜像，失败自动切换
- 可配置：游戏目录、Java 路径（可自动检测）、内存大小、额外 JVM 参数
- 模组管理：拖动 `.jar` 即可安装；拖动 `.mrpack` / `.zip` 整合包一键安装
- 实时进度条与运行日志

## 运行环境

- Windows，Python 3.10 及以上
- 依赖：PySide6、certifi

安装依赖：

```
python -m pip install -r requirements.txt
```

## 启动方式

**桌面快捷方式「OMC启动器」（钻石剑图标）** 是推荐用法，双击即开。

快捷方式会自动生成：把 `dist\SimpleMC` 整个文件夹拷到任意位置后，双击其中的 `SimpleMC.exe`，
程序首次运行会自动在桌面创建「OMC启动器」快捷方式，指向自己所在的 exe，无需手动建。

其他方式：

- 双击 `启动.bat`
- 直接运行 `dist\SimpleMC\SimpleMC.exe`

> 注意：`dist\SimpleMC` 整个文件夹要保留，exe 依赖同目录下的运行库，不能只把 exe 单独拷出来。

## 重新打包 exe

```bat
python -m pip install pyinstaller pillow
python make_icon.py
python -m PyInstaller --noconfirm --windowed --onedir --name "SimpleMC" --icon "assets\sword.ico" main.py
```

图标由原版 `diamond_sword.png` 生成，脚本是 `make_icon.py`。

## 使用步骤

1. 选择账号模式
   - 离线登录：填写玩家名即可
   - 正版登录：点击“登录微软账号”，浏览器授权后把地址栏整段网址粘回启动器
2. 选择游戏版本
3. 点击“启动游戏”；未安装的版本会先自动下载，完成后启动
4. 首次使用若未配置 Java，进入“设置”点击“自动检测”，或手动指定 java.exe

## 正版登录说明

微软登录使用官方回调地址 + 粘贴授权码的方式，**不需要你自己去 Azure 注册应用**：

1. 点「正版登录」，浏览器打开微软登录页
2. 登录完成后浏览器会停在一个白色页面，提示「你已进入一个通常不会显示的页面」——**这是正常的**，地址栏里就带着 `code=...`
3. 把这整段网址复制下来，粘到启动器弹出的输入框里，确认即可

登录成功后启动器会自动切到「正版登录」模式（下次启动也保持），账号令牌存在用户目录，退出登录即清除。

> 早期版本用 `localhost` 随机端口接收回调，那个地址没登记在官方应用里，微软会直接弹「我们无法完成你的请求」，因此改成上面的流程。

## 模组与整合包

侧边栏「模组」页：

- 单个 `.jar` 模组拖进虚线框 → 复制到游戏目录 `mods`
- `.mrpack`（Modrinth 整合包）拖进去 → 一键安装：按 `modrinth.index.json` 下载全部模组（SHA1 校验），并写入 `overrides` 配置
- `.zip` 整合包拖进去 → 抽出包内 jar 与 `config` / `overrides`；CurseForge 的 zip 若不含内嵌模组会提示需联网补全
- 也可点「选择文件…」多选添加，或「打开 mods 文件夹」直接管理

> 整合包只负责装模组和配置，不自动装 Fabric/Forge 加载器：装完按提示在启动器里装好对应版本 + 加载器的游戏版本才能进游戏。

## 目录结构

```
mc_launcher/
  main.py               程序入口
  requirements.txt      依赖清单
  core/
    config.py           配置读写
    http.py             网络请求与下载
    java_utils.py       Java 检测
    downloader.py       版本安装
    auth.py             微软正版认证
    mods.py             模组与整合包安装
    shortcut.py         桌面快捷方式
    launcher.py         启动参数拼装与进程启动
  ui/
    main_window.py      主窗口
    workers.py          后台线程
    style.py            界面样式
```

## 常见问题

- **点启动会崩溃？** 已修掉三类根因：① 之前自动选的是本机最高版本 Java（例如 Java 27），现在按版本要求精确匹配（1.21.11 用 Java 21，1.8.9 用 Java 8）；② 下载没做完整性校验，断线或错误页也会当成功，导致依赖缺失；③ natives 没解压，缺 `lwjgl.dll`。现在启动前会自检，缺文件会先自动补齐再启动。
- **提示未找到 Java**：在设置中自动检测，或安装对应版本 Java 后手动选择。游戏日志会写到 `<游戏目录>\logs\simplemc-<版本>.log`，崩溃时会直接弹出最后几行。
- **版本列表获取失败**：程序会自动切换下载源，也可在设置中手动切换。
- **内存不足或过高**：在设置中拖动滑块调整，默认 4096 MB。
- **配置与账号文件位置**：`%USERPROFILE%\.simple_mc_launcher\`
