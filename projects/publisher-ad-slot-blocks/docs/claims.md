# Claims in the README of publisher-ad-slot-blocks

- "The space is there before any script runs. The server prints the height of each slot for phone, tablet and desktop widths with the page. In Chromium the reading was 0.001 with it and 0.066 without. It works because the ad has the size that was reserved." | plugin/src/slots.php:40, plugin/blocks/ad-slot/render.php:13 | Local app in Chromium, 1360 wide: 0.001 with Reserve ad space, 0.066 without. Read the page source: the style with min-height is printed before the slot. slots.js gives the ad the chosen size
- "A slow bidder does not hold the page for long. The auction ends at the timeout, which is kept between 200 and 2000 ms. The price is a lost bid: at the default of 800 ms the highest offer arrives too late. If one bidder is late, the ads wait for the full timeout." | plugin/auction.js:21, plugin/src/slots.php:28 | Local app: at 800 ms the 4.80 offer was "too late" and the 3.10 offer won; at 1500 ms the 4.80 offer won after 1400 ms. PHP check on the limits passed
- "Slot sizes come from a fixed list. A size in the web address that is not on the list is replaced by the default, so it does not reach the page as free text. A new ad size needs a code change." | plugin/src/slots.php:17 | Opened the local page with top_desktop=1px}body{display:none in the address: the slot kept 970x250 and the injected size did not reach its style or data
- "In Chromium the reading was 0.001 with it and 0.066 without." | plugin/slots.js:31 | Read #asb-cls in the local app in Chromium at 1360 px, both settings; a later load without space read 0.065
- "A taller ad would still move the page." | plugin/src/slots.php:45 | Local container in Chromium at 1360 px, 970x250 slot, ad size changed in the browser: 970x400 read 0.012 and 970x600 read 0.027; 970x90, 300x100 and the reserved size read 0.001
- "Changing a story needs the admin password." | docker/start.sh:9 | Local container: adding, changing and deleting a story without signing in was refused by the data address (401), and one sent to /xmlrpc.php/ with a wrong password was refused (403). With a password set by hand for the trial, /xmlrpc.php/ published a post
- "The sign-in page, the admin area and remote publishing answer with "forbidden" at their usual addresses." | docker/apache.conf:4 | Requested /wp-login.php, /wp-admin/, three addresses under it and /xmlrpc.php on the local container: 403 each
- "The rule has a gap: with a slash at the end, `/wp-login.php/` still shows the sign-in form, `/xmlrpc.php/` still takes remote publishing calls and `/wp-comments-post.php/` still stores a comment without a password." | docker/apache.conf:4 | Local container: /wp-login.php/ answered 200 with the password field. A POST to /xmlrpc.php/ listed its methods, wp.newPost among them. A comment sent to /wp-comments-post.php/ without signing in was stored, held for approval and not shown on the page
- "The block editor is not part of the demo. The WordPress data address still answers." | docker/apache.conf:4 | Local container: /wp-admin/post-new.php answered 403, /wp-json/ answered 200

## Not run

- The live address: this network refuses it, so the Try it steps were done on a local copy of the same code instead.
- Everything under Run it was run. The Docker build ran with this sandbox's proxy certificate added to a scratch copy of the Dockerfile.

## Pictures

- docs/main.webp and docs/after.webp are pending: a later script takes them. None were made here.

## Unsure

- Nothing left in the README that could not be shown in the code or a local run.
