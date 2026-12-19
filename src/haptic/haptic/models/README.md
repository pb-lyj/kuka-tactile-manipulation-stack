# Haptic Inference Model Definitions

This directory retains **only the lightweight PyTorch model definitions** required by ROS 2 runtime inference nodes (e.g., `lstm_policy.py`).

- **Training scripts & experiments** have been moved to the separate research repository (`kuka-tactile-research-archive`).
- **Pretrained checkpoints (`*.pt`)** are intentionally excluded from Git. Place your checkpoints locally or point to them via environment variables:
  - `HAPTIC_ENCODER_MODEL_PATH` (default: `haptic/models/cnn_ae/best_model.pt`)
  - `HAPTIC_POLICY_MODEL_PATH` (default: `haptic/models/feature_lstm/best_model.pt`)
