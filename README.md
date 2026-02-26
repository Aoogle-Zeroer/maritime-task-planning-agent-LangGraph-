海上作业任务规划智能体
项目简介
基于 LangGraph 和大语言模型的海上船舶路径规划系统。本系统遵循《国际海上避碰规则》(COLREGs)，能够智能规划安全航线，避开静态障碍物和动态来船，并提供实时仿真演示。

主要功能
大语言模型路径规划：使用 LLM 生成初始航路点序列
COLREGs 规则注入：自动识别会遇局面（对遇、交叉、追越）
动态障碍物避让：支持静态障碍物和动态来船
路径安全验证：密集采样验证路径安全性
实时仿真演示：可视化显示船舶运动和碰撞检测
自动重试机制：规划失败时自动重新规划
系统要求
Python 3.9 或更高版本 Windows/Linux/MacOS 操作系统 稳定的网络连接（用于调用 LLM API）

安装步骤
克隆或下载本项目到本地

创建虚拟环境（推荐） python -m venv .venv .venv\Scripts\activate (Windows) source .venv/bin/activate (Linux/Mac)

安装依赖 pip install -r requirements.txt

配置环境变量 复制 .env.example 文件为 .env 在 .env 文件中填写你的 API 密钥

配置说明
编辑 .env 文件，填写以下信息：

LLM_MODEL=deepseek-chat LLM_API_KEY=你的 API 密钥 LLM_BASE_URL=https://api.deepseek.com

支持的模型服务商：

DeepSeek (deepseek-chat)
阿里云 Qwen (qwen-plus)
OpenAI (gpt-3.5-turbo)
本地 Ollama (ollama/qwen2.5)
运行方法
启动应用 streamlit run app.py

浏览器访问 默认地址：http://localhost:8501

使用流程 (1) 在侧边栏设置起点、终点坐标 (2) 设置圆形障碍物（格式：x, y, 半径） (3) 设置动态来船（格式：x, y, 航向，速度，半径） (4) 点击"生成规划"按钮 (5) 等待 LLM 生成路径 (6) 点击"开始动画"观看仿真演示

COLREGs 规则说明
本系统遵循以下国际海上避碰规则条款：

规则第 8 条：避免碰撞的行动

行动应及早进行
行动幅度应足够大
规则第 13 条：追越局面

追越船应给被追越船让路
规则第 14 条：对遇局面

两船应各自向右转向
规则第 15 条：交叉相遇局面

有他船在本船右舷的船舶应让路
规则第 16 条：让路船行动

须及早采取大幅度行动
注意事项
安全提醒

永远不要将 .env 文件上传到 GitHub
.env 文件包含敏感 API 密钥
如误上传，请立即重置 API 密钥
性能优化

动画流畅度受网络和设备性能影响
可增加 time.sleep 延迟减少闪烁
复杂场景建议减少障碍物数量
已知限制

Streamlit 动画存在轻微闪烁（框架限制）
LLM 响应速度取决于网络和服务商
复杂场景可能需要多次重试
故障排除

如果看不到图表，清除浏览器缓存
如果 API 调用失败，检查网络和 API 密钥
如果导入错误，删除 pycache 文件夹
常见问题
问：为什么动画会闪烁？ 答：这是 Streamlit 框架的限制。每次更新都需要重新渲染页面。可以通过增加帧延迟来减轻。

问：如何更换 LLM 服务商？ 答：修改 .env 文件中的 LLM_MODEL 和 LLM_BASE_URL 即可。

问：路径规划失败怎么办？ 答：系统会自动重试最多 5 次。如果仍失败，会生成备用路径。可以调整障碍物位置后重新规划。

问：如何添加更多障碍物？ 答：在侧边栏的文本框中，每行输入一个障碍物，格式为：x, y, 半径

许可证
MIT License

联系方式
如有问题或建议，请在 GitHub 仓库提交 Issue。

版本历史
v1.0.0 - 初始版本

基础路径规划功能
COLREGs 规则注入
动态来船支持
实时仿真演示
致谢
感谢以下开源项目：

LangGraph (https://github.com/langchain-ai/langgraph)
Streamlit (https://github.com/streamlit/streamlit)
LiteLLM (https://github.com/BerriAI/litellm)
Plotly (https://github.com/plotly/plotly.py)