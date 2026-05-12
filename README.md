# Baixador de YouTube v3.1

Aplicativo para Windows feito em Python/Tkinter para baixar vídeos únicos ou playlists do YouTube usando `yt-dlp`.

## Recursos

- Baixa vídeo único ou playlist.
- Escolhe qualidade: MP4 1080p, 720p, 480p, 360p ou melhor disponível.
- Modo MP4 compatível com Windows 11.
- Modo apenas áudio MP3.
- Barra de progresso por item e progresso geral da playlist.
- Suporte opcional a `cookies.txt` para vídeos com login, idade ou restrições.
- Detecção de FFmpeg local.

## Como Usar No Windows

1. Baixe ou clone este repositório.
2. Execute `instalar_dependencias.bat`.
3. Opcional, mas recomendado: execute `baixar_ffmpeg_local.bat`.
4. Execute `iniciar.bat`.
5. Cole o link do vídeo ou da playlist.
6. Escolha o modo e a qualidade.
7. Clique em `Baixar agora`.

## Requisitos

- Windows.
- Python instalado.
- Internet.
- FFmpeg é recomendado para juntar áudio e vídeo em alta qualidade e para converter MP3.

## Observações

Alguns vídeos podem falhar por login, idade, região, direitos autorais, limite do YouTube ou mudanças internas da plataforma. Nesses casos, atualize as dependências e, se necessário, use um `cookies.txt` exportado do seu navegador.

Não publique `cookies.txt` no GitHub. Ele pode conter dados de sessão da sua conta.
