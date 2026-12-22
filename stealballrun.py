import random
import tkinter as tk

WIDTH, HEIGHT, GROUND = 400, 600, 540
best_score = 0


def play_game():
    window = tk.Tk()
    window.title("Flappy Bird")
    window.resizable(False, False)
    canvas = tk.Canvas(window, width=WIDTH, height=HEIGHT, highlightthickness=0)
    canvas.pack()
    game = {}

    def new_game():
        canvas.delete("all")
        canvas.config(bg="skyblue")
        game.update(state="ready", speed=0, score=0, frame=0, pipes=[], clouds=[])

        for x, y in [(60, 90), (230, 170), (360, 60)]:
            cloud = f"cloud{x}"
            for dx, dy in [(0, 0), (25, -12), (50, 0)]:
                canvas.create_oval(x + dx, y + dy, x + dx + 50, y + dy + 30,
                                   fill="white", outline="", tags=cloud)
            game["clouds"].append(cloud)

        canvas.create_rectangle(0, GROUND, WIDTH, HEIGHT, fill="#ded895", outline="", tags="ground")
        canvas.create_rectangle(0, GROUND, WIDTH, GROUND + 18, fill="#73bf2e", outline="", tags="ground")

        game["body"] = canvas.create_oval(80, 280, 114, 308, fill="gold", width=2, tags="bird")
        canvas.create_oval(98, 283, 110, 295, fill="white", tags="bird")
        canvas.create_oval(104, 287, 108, 291, fill="black", tags="bird")
        canvas.create_polygon(110, 295, 124, 299, 110, 304, fill="orange", outline="black", tags="bird")
        game["wing"] = canvas.create_oval(76, 292, 96, 303, fill="white", tags="bird")

        game["text"] = canvas.create_text(200, 50, text="0", fill="white", font=("Arial", 36, "bold"))
        game["message"] = canvas.create_text(
            200, 210, justify="center", font=("Arial", 18, "bold"),
            text=f"FLAPPY BIRD\n\nPress SPACE or click to fly\nP = pause\nBest: {best_score}")

    def add_pipe(gap_size):
        top_end = random.randint(70, GROUND - gap_size - 70)
        bottom_start = top_end + gap_size
        tag = f"pipe{game['frame']}"
        solid = []
        for box in [(400, -10, 460, top_end), (394, top_end - 22, 466, top_end),
                    (400, bottom_start, 460, GROUND), (394, bottom_start, 466, bottom_start + 22)]:
            solid.append(canvas.create_rectangle(*box, fill="#5cb82c", outline="#2f6b12",
                                                 width=3, tags=tag))
        coin = None
        if random.random() < 0.5:
            middle = top_end + gap_size // 2
            coin = canvas.create_oval(418, middle - 12, 442, middle + 12, fill="yellow",
                                      outline="orange", width=4, tags=tag)
        game["pipes"].append({"tag": tag, "solid": solid, "coin": coin, "passed": False})

    def add_points(points):
        game["score"] += points
        canvas.itemconfig(game["text"], text=game["score"])
        # night falls every 20 points
        canvas.config(bg="#2b3a67" if (game["score"] // 20) % 2 else "skyblue")

    def end_game():
        global best_score
        game["state"] = "over"
        score = game["score"]
        new_record = "NEW BEST!\n" if score > best_score else ""
        best_score = max(best_score, score)
        medal = "Gold" if score >= 30 else "Silver" if score >= 20 else "Bronze" if score >= 10 else "None"
        canvas.create_rectangle(60, 200, 340, 400, fill="#fff4c2", outline="#8a5a00", width=4)
        canvas.create_text(200, 300, justify="center", font=("Arial", 18, "bold"),
                           text=f"GAME OVER\n{new_record}\nScore: {score}\nBest: {best_score}"
                                f"\nMedal: {medal}\n\nPress R to restart")

    def game_loop():
        if game["state"] == "playing":
            update()
        window.after(25, game_loop)

    def update():
        level = game["score"] // 5
        pipe_speed = min(4 + level * 0.4, 8)
        gap_size = max(175 - level * 6, 130)

        # spawn by distance so pipes stay evenly spaced
        if not game["pipes"] or canvas.coords(game["pipes"][-1]["solid"][0])[0] < 180:
            add_pipe(gap_size)
        game["frame"] += 1

        for cloud in game["clouds"]:
            canvas.move(cloud, -1, 0)
            if canvas.bbox(cloud)[2] < 0:
                canvas.move(cloud, WIDTH + 100, 0)

        game["speed"] = min(game["speed"] + 0.5, 10)
        canvas.move("bird", 0, game["speed"])
        x1, y1, x2, y2 = canvas.coords(game["body"])
        canvas.itemconfig(game["wing"], state="hidden" if game["frame"] % 10 < 3 else "normal")
        touching = canvas.find_overlapping(x1 + 3, y1 + 3, x2 - 3, y2 - 3)
        crashed = y1 <= 0 or y2 >= GROUND

        for pipe in game["pipes"][:]:
            canvas.move(pipe["tag"], -pipe_speed, 0)
            if any(part in touching for part in pipe["solid"]):
                crashed = True
            if pipe["coin"] in touching:
                canvas.delete(pipe["coin"])
                pipe["coin"] = None
                add_points(2)
            right = canvas.coords(pipe["solid"][0])[2]
            if not pipe["passed"] and right < x1:
                pipe["passed"] = True
                add_points(1)
            if right < -10:
                canvas.delete(pipe["tag"])
                game["pipes"].remove(pipe)

        canvas.tag_raise("ground")
        canvas.tag_raise("bird")
        canvas.tag_raise(game["text"])
        if crashed:
            end_game()

    def flap(event=None):
        if game["state"] == "ready":
            game["state"] = "playing"
            canvas.delete(game["message"])
        if game["state"] == "playing":
            game["speed"] = -7.5

    def pause(event):
        if game["state"] == "playing":
            game["state"] = "paused"
        elif game["state"] == "paused":
            game["state"] = "playing"

    def restart(event):
        if game["state"] == "over":
            new_game()

    window.bind("<space>", flap)
    window.bind("<Button-1>", flap)
    for key in ("p", "P"):
        window.bind(f"<{key}>", pause)
    for key in ("r", "R"):
        window.bind(f"<{key}>", restart)

    new_game()
    game_loop()
    window.mainloop()


if __name__ == "__main__":
    play_game()
