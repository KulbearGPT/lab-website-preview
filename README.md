# Lab website preview

Test copy of a new website for the Vision and Learning Lab, University of Alberta. It is not the official site, which stays at <https://vision-and-learning-lab-ualberta.github.io/>. Every page asks search engines not to index it.

`data/` holds the public content and `build.py` turns it into static pages (Python 3.12 or later, no packages needed). [FORMAT.md](FORMAT.md) describes the content. Each push to `main` rebuilds and deploys the site. To rebuild by hand, open Actions, choose "Build and deploy" and click "Run workflow". If the content is invalid, nothing is deployed and the last version stays up.
