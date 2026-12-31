# Lab website preview

This is the [public preview](https://kulbeargpt.github.io/lab-website-preview/) of the Vision and Learning Lab website. It asks search engines not to index it. The [official site](https://vision-and-learning-lab-ualberta.github.io/) is separate.

## Updating the preview

Edit public entries in LabHub under **Public Website Management**. **Build and deploy** checks LabHub at 00:23 and 12:23 UTC each day, on pushes to main and on manual runs from Actions. GitHub can delay scheduled jobs. The workflow needs no LabHub credentials. It publishes only changed static output. The checked-in data folder is an older offline example and is never used for deployment.

The [public feed](https://uavllab.up.railway.app/api/public/website/v1/) supplies the [version 1 data](FORMAT.md) under `site` and the referenced JPEGs under `images` as base64. The [last deployment manifest](https://kulbeargpt.github.io/lab-website-preview/sync.json) holds counts and an output digest. If a section loses more than 20% of its records, the download fails or validation fails, the previous version stays live. Check the failed run and the public entries in LabHub before retrying. If a large drop was intentional, review the counts and adjust the guard in a reviewed change. Hidden entries on the previous deployment remain visible until publication succeeds.

To test a build, run `python3 sync_preview.py` with Python 3.13 from a clean checkout without an existing `_site/` directory. This builds locally without publishing.
