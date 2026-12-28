output "public_ip" {
  description = "アプリにアクセスするためのパブリックIP(Elastic IP)"
  value       = aws_eip.app.public_ip
}

output "ssh_command" {
  description = "SSH 接続コマンド"
  value       = "ssh -i <your-key.pem> ec2-user@${aws_eip.app.public_ip}"
}

output "app_url" {
  description = "アプリのURL(DNS設定前の暫定アクセス先)"
  value       = "http://${aws_eip.app.public_ip}"
}