variable "aws_region" {
  description = "デプロイ先 AWS リージョン"
  type        = string
  default     = "ap-northeast-1"
}

variable "project_name" {
  description = "リソース名のプレフィックス"
  type        = string
  default     = "game-assets"
}

variable "instance_type" {
  description = "EC2 インスタンスタイプ。少人数なら t3.small 程度で十分"
  type        = string
  default     = "t3.small"
}

variable "key_pair_name" {
  description = "SSH 接続用の既存 EC2 キーペア名(事前にコンソールで作成)"
  type        = string
}

variable "root_volume_size" {
  description = "ルートEBSボリュームのサイズ(GB)。写真をDBに保存するため余裕を持たせる"
  type        = number
  default     = 30
}

variable "allowed_ssh_cidrs" {
  description = "SSH(22)を許可する CIDR。自社のグローバルIP等に絞ることを強く推奨"
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "allowed_http_cidrs" {
  description = "HTTP/HTTPS(80/443)を許可する CIDR。社内限定なら自社IPに絞る"
  type        = list(string)
  default     = ["0.0.0.0/0"]
}