// Copyright (C) 2026 Faltiy
// SPDX-License-Identifier: GPL-3.0-only

//! Scores positions with the integer code from bullet's `examples/simple.rs`, Copyright (c) 2023
//! Jamie Whiting, MIT License (see THIRD_PARTY_NOTICES.md), to compare with src/nnue.blood. Reads
//! positions as FENs from stdin and prints one score each. The inputs come from bullet's own
//! `Chess768`, the code that training uses. See scripts/net_check.py.

use std::io::{Read, stdin};

use bullet_lib::game::{
    formats::bulletformat::ChessBoard,
    inputs::{Chess768, SparseInputType},
};

const QA: i16 = 255;
const QB: i16 = 64;
const SCALE: i32 = 400;

fn screlu(x: i16) -> i32 {
    let y = i32::from(x).clamp(0, i32::from(QA));
    y * y
}

fn main() {
    let path = std::env::args().nth(1).expect("usage: reference QUANTISED.BIN < FENS");
    let bytes = std::fs::read(path).expect("cannot read the net");
    let numbers: Vec<i16> = bytes.as_chunks::<2>().0.iter().map(|b| i16::from_le_bytes(*b)).collect();
    // 771 numbers for each unit of width, one more, and padding that is too short for another unit.
    let width = (numbers.len() - 1) / 771;
    let (feature_weights, rest) = numbers.split_at(768 * width);
    let (feature_bias, rest) = rest.split_at(width);
    let (output_weights, rest) = rest.split_at(2 * width);
    let output_bias = rest[0];

    let mut text = String::new();
    stdin().read_to_string(&mut text).expect("cannot read the positions");
    for fen in text.lines() {
        let pos: ChessBoard = format!("{fen} | 0 | 0.0").parse().expect("bad position");
        let mut us = feature_bias.to_vec();
        let mut them = feature_bias.to_vec();
        Chess768.map_features(&pos, |our, their| {
            for (i, d) in us.iter_mut().zip(&feature_weights[our * width..][..width]) {
                *i += *d
            }
            for (i, d) in them.iter_mut().zip(&feature_weights[their * width..][..width]) {
                *i += *d
            }
        });

        // From here on as in `Network::evaluate`.
        let mut output = 0;
        for (&input, &weight) in us.iter().zip(&output_weights[..width]) {
            output += screlu(input) * i32::from(weight);
        }
        for (&input, &weight) in them.iter().zip(&output_weights[width..]) {
            output += screlu(input) * i32::from(weight);
        }
        output /= i32::from(QA);
        output += i32::from(output_bias);
        output *= SCALE;
        output /= i32::from(QA) * i32::from(QB);
        println!("{output}");
    }
}
