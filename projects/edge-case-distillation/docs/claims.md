# Claims

- "Scores come from clips that are not offered for labelling." | src/edgedistill/loop.py:27 | loaded the loop, ran two rounds: no row is shared between the two sets, and picked ids stay inside the 8,000
- "A separate set of 6,000 clips is generated with its own seed, and the picker chooses only from the other 8,000." | src/edgedistill/loop.py:121 | same run
- "The large model's own layers stay frozen." | src/edgedistill/loop.py:25 | compared the teacher's weights before and after two targeted rounds: unchanged
- "The limit: before that, the large model was pretrained to recover the hidden numbers the generator used to make each clip, which real footage would not give." | src/edgedistill/pretrain.py:22 | read the loss: mean squared error against z
- "The small model learns mainly from the large model's answers." | src/edgedistill/loop.py:75 | read the loss: distillation plus half the labelled loss
- "It trains on 600 rare-looking and 2,400 random clips labelled by the large model, some of them repeats, plus the labels." | src/edgedistill/loop.py:65 | read the pool: 600 rare-looking plus 2,400 random
- "In search, the large model only re-orders a shortlist." | src/edgedistill/loop.py:166 | search returned reranked 200 of 8,000 scanned
- "Targeted picking looks for rare and doubtful clips." | src/edgedistill/loop.py:131 | ran one targeted and one random round: 31 of 60 rare against 3 of 60
- "For each of five rare events it takes 12 clips, ranked by how likely they are to be that event and how much the models disagree." | src/edgedistill/loop.py:133 | read the loop; 60 per round observed
- "The limit: more rare clips does not mean a better score at once." | src/edgedistill/loop.py:121 | POST /round: after one round targeted 0.568, random 0.593; after four, 0.685 and 0.638
- "In my run, random picking led after one round and targeted picking led after four." | src/edgedistill/loop.py:121 | same run, local CPU
- "Models: the large model has one encoder per input and two joining layers." | src/edgedistill/models.py:21 | read the class

## Not run

- The live address is refused by this session's network. The Try it steps were run in a browser against a local server.
- The Docker image was not built.

## Pictures

Pending. Not taken by me.

## Unsure

Scores depend on the PyTorch build and processor, so the README gives no score as a fixed result.
