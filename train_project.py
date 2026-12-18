"""Train and export the Team 24 word and gesture models using the assignment quantizer."""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch

import team_audio as audio
import team_motion as motion
from features import features
from project_training_lib import make_model, save


def normalize(train, test):
    mu = train.mean(axis=(0, 1)).astype(np.float32)
    sd = train.std(axis=(0, 1)).astype(np.float32)
    sd = np.where(sd > 0, sd, 1).astype(np.float32)
    def transform(x):
        return ((x - mu) / sd).reshape(len(x), -1).astype(np.float32)
    return transform(train), transform(test), mu, sd


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--team", type=int, default=24)
    parser.add_argument("--bits", type=int, default=8)
    parser.add_argument("--method", choices=("float", "ptq", "qat"), default="qat")
    args = parser.parse_args()
    torch.set_num_threads(2)
    np.random.seed(args.team)
    start = time.perf_counter()
    def word_features(x):
        return features(x, 16000, 480, 320, 512, 40, 13).astype(np.float32)
    print("Preparing word features", flush=True)
    words = audio.clip_list(args.team)
    tests = audio.test_clip_list(args.team)
    X = np.array([word_features(audio.get_clip(args.team, i, 16000, True, v))
                  for v in range(5) for i, _ in words])
    y = np.array([audio.CLASSES.index(label) for _ in range(5) for _, label in words])
    Xt = np.array([word_features(audio.get_test_clip(args.team, i)) for i, _ in tests])
    yt = np.array([audio.CLASSES.index(label) for _, label in tests])
    X, Xt, mu, sd = normalize(X, Xt)
    kind, model = make_model(X, y, Xt, yt, [637, 64, 32, 6], args.method, args.bits, args.team)
    save("model_word.npz", kind, model, args.bits, f"team{args.team}_{args.method}{args.bits}_word", mu, sd)
    print("Preparing gesture windows", flush=True)
    train = motion.train_list(args.team)
    test = motion.test_list(args.team)
    X = np.array([motion.get_window(args.team, i) for i, _ in train], dtype=np.float32)
    Xt = np.array([motion.get_window(args.team, i, test=True) for i, _ in test], dtype=np.float32)
    y = np.array([motion.GESTURES.index(label) for _, label in train])
    yt = np.array([motion.GESTURES.index(label) for _, label in test])
    X, Xt, mu, sd = normalize(X, Xt)
    kind, model = make_model(X, y, Xt, yt, [600, 64, 32, 6], args.method, args.bits, args.team)
    save("model_gesture.npz", kind, model, args.bits, f"team{args.team}_{args.method}{args.bits}_gesture", mu, sd)
    print(f"Training elapsed: {time.perf_counter() - start:.1f} s", flush=True)


if __name__ == "__main__":
    main()
