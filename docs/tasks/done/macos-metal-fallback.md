# Apple Silicon の AI 変換と退避 (#5)

REQ-14-2。Metal の機器判定を単体テストし、M1 Max で GPU 推論、CPU 指定、
デバイスなし、モデル破損、シェーダー失敗後の連続変換を確認した。
[再現手順と結果](../../verification/macos-metal-fallback.md)。初回 Space の実測と改善は #11 で扱う。
