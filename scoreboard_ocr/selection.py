"""Select scoreboard regions on a frame held in memory."""

import math
from typing import cast

from PIL import Image

from .profiles import Box, Profile, _contains


def select_profile(
    image: Image.Image, profile_id: str, *, fps: float = 2, stop_after_s: float = 1.5,
) -> Profile | None:
    """Draw regions in a desktop window. Return None if the analyst cancels."""
    import tkinter as tk

    from PIL import ImageTk

    window = tk.Tk()
    try:
        window.title(f"Scoreboard regions — {profile_id}")
        displayed = image.copy()
        displayed.thumbnail((max(1, window.winfo_screenwidth() - 80),
                             max(1, window.winfo_screenheight() - 180)))
        photo = ImageTk.PhotoImage(displayed, master=window)
        width, height = displayed.size
        scale_x, scale_y = image.width / width, image.height / height

        prompt = tk.StringVar(window)
        tk.Label(window, textvariable=prompt).pack(pady=6)
        canvas = tk.Canvas(window, width=width, height=height, highlightthickness=0)
        canvas.create_image(0, 0, image=photo, anchor="nw")
        canvas.pack()
        controls = tk.Frame(window)
        controls.pack(pady=6)

        fields = ("scoreboard", "game clock", "play clock", "down", "distance")
        regions: list[Box | None] = []
        origin: tuple[int, int] | None = None
        candidate: Box | None = None

        def update_prompt(message: str | None = None) -> None:
            optional = " (optional)" if len(regions) >= 2 else ""
            prompt.set(message or f"Drag to select the {fields[len(regions)]}{optional}.")

        def point(event: tk.Event) -> tuple[int, int]:
            return min(max(event.x, 0), width - 1), min(max(event.y, 0), height - 1)

        def begin(event: tk.Event) -> None:
            nonlocal origin, candidate
            origin, candidate = point(event), None
            canvas.delete("draft")
            use_button.configure(state="disabled")
            update_prompt()

        def draw(event: tk.Event) -> None:
            nonlocal candidate
            if origin is None:
                return
            x, y = point(event)
            left, right = sorted((origin[0], x))
            top, bottom = sorted((origin[1], y))
            canvas.delete("draft")
            canvas.create_rectangle(left, top, right + 1, bottom + 1, outline="yellow", width=2, tags="draft")
            candidate = (math.floor(left * scale_x), math.floor(top * scale_y),
                         min(image.width, math.ceil((right + 1) * scale_x)),
                         min(image.height, math.ceil((bottom + 1) * scale_y)))

        def finish(event: tk.Event) -> None:
            nonlocal origin, candidate
            draw(event)
            origin = None
            if candidate is None:
                return
            if regions and not _contains(cast(Box, regions[0]), candidate):
                candidate = None
                update_prompt(f"Select the {fields[len(regions)]} inside the scoreboard outline.")
                return
            use_button.configure(state="normal")

        def accept(region: Box | None) -> None:
            nonlocal candidate
            if not regions and region is not None:
                canvas.itemconfigure("draft", outline="cyan", tags="scoreboard")
            regions.append(region)
            candidate = None
            canvas.delete("draft")
            use_button.configure(state="disabled")
            if len(regions) == len(fields):
                window.quit()
            else:
                skip_button.configure(state="normal" if len(regions) >= 2 else "disabled")
                update_prompt()

        use_button = tk.Button(controls, text="Use region", state="disabled", command=lambda: accept(candidate))
        use_button.pack(side="left", padx=4)
        skip_button = tk.Button(controls, text="Skip field", state="disabled", command=lambda: accept(None))
        skip_button.pack(side="left", padx=4)
        tk.Button(controls, text="Cancel", command=window.quit).pack(side="left", padx=4)
        window.protocol("WM_DELETE_WINDOW", window.quit)
        window.bind("<Escape>", lambda _: window.quit())
        canvas.bind("<ButtonPress-1>", begin)
        canvas.bind("<B1-Motion>", draw)
        canvas.bind("<ButtonRelease-1>", finish)
        update_prompt()
        window.mainloop()

        if len(regions) != len(fields):
            return None
        scoreboard, game_clock, play_clock, down, distance = regions
        return Profile(profile_id, image.size, cast(Box, scoreboard), cast(Box, game_clock),
                       fps, stop_after_s, play_clock, down, distance)
    finally:
        window.destroy()
