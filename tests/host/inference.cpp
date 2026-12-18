#include <cstdio>
#include <cstdlib>
#include "../../doorbell_system/mlp.h"
#include "../../doorbell_system/word_model.h"
#include "../../doorbell_system/gesture_model.h"

int main(int argc, char **argv) {
  if (argc != 2) return 2;
  const MlpModel *model = std::atoi(argv[1]) ? &GEST_MODEL : &WORD_MODEL;
  MlpRun run;
  if (!mlpBegin(run, model)) return 3;
  float input[MLP_MAX_WIDTH], probs[16];
  for (int i = 0; i < model->sizes[0]; ++i) {
    int c = i % model->channels;
    float pattern = ((i * 17) % 101 - 50) / 20.0f;
    input[i] = model->mu[c] + model->sd[c] * pattern;
  }
  mlpRun(run, input, probs);
  for (int i = 0; i < model->nClasses; ++i) std::printf("%.9g\n", probs[i]);
  return 0;
}
