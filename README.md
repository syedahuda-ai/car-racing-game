# 🏎️ TURBO RACE 3D — Streamlit Web Game

A fully playable pseudo-3D car racing game that runs directly in the browser via **Streamlit**.

## 🚀 Deploy on Streamlit Cloud (from GitHub)

1. Push this repo to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Click **"New app"**
4. Select your GitHub repo
5. Set **Main file path** to `app.py`
6. Click **Deploy!**

## 📁 Files

```
├── app.py            ← The entire game (Streamlit + HTML5 Canvas)
├── requirements.txt  ← Only needs: streamlit
└── README.md
```

## 🎮 Controls

| Key | Action |
|-----|--------|
| `↑` / `W` | Accelerate |
| `↓` / `S` | Brake |
| `←` / `A` | Steer Left |
| `→` / `D` | Steer Right |
| `ESC` | Pause |

> **Click the game area first** to enable keyboard input.

## 🏆 Features

- Pseudo-3D road with perspective, curves, trees, clouds
- 3 Difficulty levels: Easy / Medium / Hard
- Overtake combo scoring system
- Animated player & enemy cars
- Speedometer HUD
- Persistent high scores (localStorage)
- Full menu system: Main Menu, Difficulty, Pause, Game Over, Leaderboard

## 🛠️ Run Locally

```bash
pip install streamlit
streamlit run app.py
```
