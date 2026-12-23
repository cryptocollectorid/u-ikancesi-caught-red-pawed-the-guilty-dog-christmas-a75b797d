# u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d

[![make.fun · u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)
[![Rank](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/cryptocollectorid/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/rank.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)
[![Reward](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/cryptocollectorid/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/reward.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)

## Caught Red-Pawed: The Guilty Dog Christmas Picture Contest

A pure-stdlib Python program that renders one cartoon PNG: a dog caught red-pawed beside the wrecked Christmas dinner — turkey upside down on the floor, broken plates, gravy paw-prints, crumbs on his muzzle, and the widest, most innocent side-glance he can manage. He was framed. Obviously.

The image (1024x1024, well under 1 MiB) is drawn shape by shape on a supersampled canvas, box-downsampled for anti-aliasing, and encoded as PNG with `zlib`/`struct` — no PIL, no network, no dependencies.

## Run it

```sh
python3 main.py
```

Writes the entry file to `$MAKEFUN_OUTPUT_DIR` (default `/output`).
