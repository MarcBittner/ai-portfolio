# Launch cut room

A small content team has a launch message and needs a short social video. This turns it into a hook, a timed storyboard, shot prompts and a preview cut to the beat.

**Live demo: [launch-cut-room-demo.tanglement.dev](https://launch-cut-room-demo.tanglement.dev)**

The products and samples are made up. No AI model is called: the hooks, storyboard and prompts are
written by fixed rules, for you to paste into your own image and video tools. Preview frames are
drawn placeholders until you attach your own clips, which stay in your browser.

## Try it

1. Pick a sample product, or type your own launch message, and press **Write the storyboard**.
2. Choose one of five hooks. Change captions, lengths or the order of the shots.
3. Press **Try a rushed edit**, read what the checks say, then press **Fix timing**.
4. Press **Play**. **Save as video** records the preview; **Show the shot sheet** lists every shot for a motion designer.

## Run it

```
npm start   # http://localhost:8080
npm test
```

Node 22, no dependencies. The logic is in `web/cut.mjs`.
