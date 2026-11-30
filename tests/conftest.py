import os
import sys
from pathlib import Path

# 单元测试不依赖真实 Key；导入 app 时不应因为缺少凭据失败
os.environ.setdefault("DASHSCOPE_API_KEY", "test-key")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
