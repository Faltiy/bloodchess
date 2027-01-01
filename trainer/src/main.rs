// Copyright (C) 2026 Faltiy
// SPDX-License-Identifier: GPL-3.0-only

//! Trains a `(768 -> 128)x2 -> 1` net on training games from `bloodchess datagen`.
//! Based on bullet's `examples/simple.rs`, Copyright (c) 2023 Jamie Whiting, MIT License: see
//! THIRD_PARTY_NOTICES.md. How to use it: docs/training.md.

use std::{path::Path, process::exit, str::FromStr};

use bullet_lib::{
    game::inputs::Chess768,
    nn::optimiser::AdamW,
    trainer::{
        save::SavedFormat,
        schedule::{TrainingSchedule, TrainingSteps, lr, wdl},
        settings::LocalSettings,
    },
    value::{
        ValueTrainerBuilder,
        loader::viribinpack::{Filter, ViriBinpackLoader},
    },
};

// The same as in src/nnue.blood. `pack-net` takes the width from the file's size.
const WIDTH: usize = 128;
const QA: i16 = 255;
const QB: i16 = 64;
const SCALE: i32 = 400;

const BATCH_SIZE: usize = 16_384;

const USAGE: &str = "usage: trainer FILE.vf... [options]
  --name NAME          name of the checkpoints (net)
  --out DIR            where they go (checkpoints)
  --superbatches N     how often to log, save and lower the learning rate (40)
  --batches N          batches of 16,384 positions in each superbatch (6104)
  --save-every N       superbatches between checkpoints (10)
  --result-weight X    0 learns only the search score, 1 only the game result (0.75)
  --threads N          threads that read the data (4)
  --buffer-mb N        memory for shuffling positions (1024)";

struct Options {
    files: Vec<String>,
    name: String,
    out: String,
    superbatches: usize,
    batches: usize,
    save_every: usize,
    result_weight: f32,
    threads: usize,
    buffer_mb: usize,
}

fn number<T: FromStr>(key: &str, text: &str) -> Result<T, String> {
    text.parse().map_err(|_| format!("{key}: {text} is not a usable number"))
}

fn parse(args: impl Iterator<Item = String>) -> Result<Options, String> {
    let mut o = Options {
        files: vec![],
        name: "net".into(),
        out: "checkpoints".into(),
        superbatches: 40,
        batches: 6104,
        save_every: 10,
        result_weight: 0.75,
        threads: 4,
        buffer_mb: 1024,
    };
    let mut args = args;
    while let Some(key) = args.next() {
        if !key.starts_with("--") {
            o.files.push(key);
            continue;
        }
        let value = args.next().ok_or(format!("{key} needs a value"))?;
        match key.as_str() {
            "--name" => o.name = value,
            "--out" => o.out = value,
            "--superbatches" => o.superbatches = number(&key, &value)?,
            "--batches" => o.batches = number(&key, &value)?,
            "--save-every" => o.save_every = number(&key, &value)?,
            "--result-weight" => o.result_weight = number(&key, &value)?,
            "--threads" => o.threads = number(&key, &value)?,
            "--buffer-mb" => o.buffer_mb = number(&key, &value)?,
            _ => return Err(format!("unknown option {key}")),
        }
    }
    if o.files.is_empty() {
        return Err("no training file given".into());
    }
    // bullet would wait forever for positions from an empty file.
    for file in &o.files {
        if !Path::new(file).metadata().is_ok_and(|m| m.is_file() && m.len() > 0) {
            return Err(format!("{file} is missing or empty"));
        }
    }
    if [o.superbatches, o.batches, o.save_every, o.threads, o.buffer_mb].contains(&0) {
        return Err("the counts must be at least 1".into());
    }
    if !(0.0..=1.0).contains(&o.result_weight) {
        return Err("--result-weight must be from 0 to 1".into());
    }
    Ok(o)
}

fn main() {
    let o = parse(std::env::args().skip(1)).unwrap_or_else(|problem| {
        eprintln!("trainer: {problem}\n{USAGE}");
        exit(2);
    });
    if let Err(e) = std::fs::create_dir_all(&o.out) {
        eprintln!("trainer: cannot create {}: {e}", o.out);
        exit(2);
    }

    let mut trainer = ValueTrainerBuilder::default()
        .dual_perspective()
        // Its default limits keep every weight within 1.98.
        .optimiser(AdamW)
        .inputs(Chess768)
        // The order and rounding that src/nnue.blood expects.
        .save_format(&[
            SavedFormat::id("l0w").round().quantise::<i16>(QA),
            SavedFormat::id("l0b").round().quantise::<i16>(QA),
            SavedFormat::id("l1w").round().quantise::<i16>(QB),
            SavedFormat::id("l1b").round().quantise::<i16>(QA * QB),
        ])
        .loss_fn(|output, target| output.sigmoid().squared_error(target))
        .build(|builder, stm_inputs, ntm_inputs| {
            let l0 = builder.new_affine("l0", 768, WIDTH);
            let l1 = builder.new_affine("l1", 2 * WIDTH, 1);
            let stm = l0.forward(stm_inputs).screlu();
            let ntm = l0.forward(ntm_inputs).screlu();
            l1.forward(stm.concat(ntm))
        });

    let schedule = TrainingSchedule {
        net_id: o.name,
        eval_scale: SCALE as f32,
        steps: TrainingSteps {
            batch_size: BATCH_SIZE,
            batches_per_superbatch: o.batches,
            start_superbatch: 1,
            end_superbatch: o.superbatches,
        },
        wdl_scheduler: wdl::ConstantWDL { value: o.result_weight },
        // bullet's example lowers the rate after 18 of 40 superbatches. Keep that share.
        lr_scheduler: lr::StepLR { start: 0.001, gamma: 0.1, step: (o.superbatches * 18).div_ceil(40) },
        save_rate: o.save_every,
    };
    let settings = LocalSettings { threads: o.threads, test_set: None, output_directory: &o.out, batch_queue_size: 64 };

    // `skip_reason` in src/dataset.blood follows this filter. Change both together.
    let files: Vec<&str> = o.files.iter().map(String::as_str).collect();
    let data = ViriBinpackLoader::new_interleave_multiple(&files, o.buffer_mb, o.threads, Filter::default());
    trainer.run(&schedule, &settings, &data);
}
