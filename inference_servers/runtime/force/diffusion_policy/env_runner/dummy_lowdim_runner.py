from typing import Dict
from diffusion_policy.policy.base_lowdim_policy import BaseLowdimPolicy
from diffusion_policy.env_runner.base_lowdim_runner import BaseLowdimRunner


class DummyLowdimRunner(BaseLowdimRunner):
    """
    用于离线训练的虚拟 Runner，不执行任何实际的环境交互
    """

    def __init__(self, output_dir):
        super().__init__(output_dir)

    def run(self, policy: BaseLowdimPolicy) -> Dict:
        """
        返回空的评估结果
        """
        return {
            "test_mean_score": 0.0,
            "test_max_score": 0.0,
            "test_min_score": 0.0,
        }
