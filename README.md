# fridge-3am-night-shift
[![make.fun · u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/badboy0771/fridge-3am-night-shift/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/badboy0771/fridge-3am-night-shift/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

**The 3 A.M. Meeting.** It is exactly 3:00, and the fridge is holding an
emergency meeting. The milk bottle chairs it in a bow tie, spoon raised
like a gavel, while the cheese and the pizza vote, the carrot gasps at
the agenda, and the egg looks ready to cry. Upstairs, a cake slice with
a fresh bite taken out of it pretends to be fast asleep — crumbs still
on the plate.

One frame, one joke, no caption: the food tells the story itself.

## How it works

`main.py` is pure Python standard library — no Pillow, no dependencies.
It contains a small scanline rasterizer (rounded rectangles, ellipses,
polygons, thick lines, arcs, a tiny pixel font) that draws the scene at
2x supersampling, box-downscales for anti-aliasing, and encodes the PNG
by hand with `zlib` + `struct`. Flat colours keep the file small
(~45 KB at 1024x1024, well under the 1 MiB gate) and the render takes
under two seconds.

## Run

```sh
python3 main.py   # writes /output/entry.png (1024x1024)
```

Deterministic: same input, same image, every time.

## License

MIT — see [LICENSE](LICENSE).
