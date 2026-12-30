SAMPLES = {
    "defect": (
        "Camera defect check (CNN)",
        """# small vision model for an edge camera
input x : 1x3x64x64
c1 = conv2d(x, out=32, k=3, s=2, p=1)
b1 = batchnorm(c1)
r1 = relu(b1)
c2 = conv2d(r1, out=64, k=3, s=2, p=1)
b2 = batchnorm(c2)
r2 = relu(b2)
c3 = conv2d(r2, out=64, k=3, p=1)
b3 = batchnorm(c3)
sum = add(b3, r2)          # residual branch
r3 = relu(sum)
aux = conv2d(r3, out=16, k=1)   # left over from training
pool = gap(r3)
drop = dropout(pool)
fc = linear(drop, out=4)
prob = softmax(fc)
output prob
""",
    ),
    "keyword": (
        "Wake-word spotter (CNN)",
        """input x : 1x1x40x64
c1 = conv2d(x, out=64, k=3, s=2, p=1)
b1 = batchnorm(c1)
r1 = relu(b1)
m1 = maxpool(r1, k=2, s=2)
c2 = conv2d(m1, out=128, k=3, p=1)
b2 = batchnorm(c2)
r2 = relu(b2)
pool = gap(r2)
fc = linear(pool, out=12)
output fc
""",
    ),
    "encoder": (
        "Transformer feed-forward block",
        """input x : 1x64x768
norm = layernorm(x)
up = linear(norm, out=3072)
act = gelu(up)
down = linear(act, out=768)
drop = dropout(down)
res = add(drop, x)
output res
""",
    ),
}
