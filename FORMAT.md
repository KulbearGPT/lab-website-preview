# Lab website data format, version 1

LabHub exports one folder. `build.py` turns it into the static website. Nothing else passes between the two.

```
export/
  site.json
  images/people/<id>.jpg
  images/publications/<name>.jpg
```

`site.json` is UTF-8 with the keys `version` (1), `people`, `publications`, `talks` and `news`. It contains only records that may be public. Every field below is present. A field without a value is `null`, `""` or `[]` as shown. `initial/` is a complete example in this format.

## people

| Field | Value |
|---|---|
| `id` | Stable key, `[a-z0-9_-]+`. `source_key` in LabHub, or the slug when there is none. Never changes after first publication |
| `slug` | Page address, `/author/<slug>/`. Never changes after first publication |
| `name` | Public name |
| `name_on_papers` | Name used in author lists when it differs from `name`, else `null` |
| `group` | `director`, `member` or `alumni` |
| `position` | `postdoc`, `phd`, `visiting_phd`, `msc`, `engineer`, `intern`, or `null` for the director |
| `degree`, `graduation_year`, `degree_note` | `"PhD"`, `2022`, `"NTU / A*STAR"`. Each may be `null` |
| `current_role` | Present position of an alumnus, or `null` |
| `topics` | Up to three entries from the topic list |
| `biography` | Plain text, blank line between paragraphs, may be `""` |
| `education` | List, newest first, of `{"degree": "PhD in Computer Science", "institution": "Lanzhou University", "years": "2019–2023"}`. Plain text; `years` may be `""` or `"2023–present"`; the list may be `[]` |
| `links` | Object with any of `homepage`, `scholar`, `github`, `linkedin`. http or https only |
| `portrait` | Path under `images/`, or `null` for the default picture |

The builder derives titles, headings and order. Members are grouped by position, then sorted by name. Alumni are grouped as postdocs, PhD and visiting PhD students, MSc students, research engineers and interns, then sorted by graduation year (newest first, missing last) and name. An alumnus with a `degree` is shown as "PhD, 2024"; without one, by position.

Topics: 3D Generation, 3D Reconstruction, 3D Representation, Character Animation, Crop Monitoring, Digital Humans, Event-Based Vision, Facial Analysis, Gesture Recognition, Human Pose Analysis, Human Pose Estimation, Human-Object Interaction, Image Generation, Image Processing, Image Segmentation, Intelligent Transportation, Medical Imaging, Multimodal Learning, Natural Language Processing, Neuromorphic Computing, Object Detection, Pattern Recognition, Plant Science, Precision Agriculture, Remote Sensing, Robotics, Sports Analysis, Statistical Learning, Transfer Learning, Video Generation, Video Understanding, Visual Saliency, Visual Tracking.

## publications

| Field | Value |
|---|---|
| `id` | Page address, `/publication/<id>/`, `[a-z0-9_-]+`. Never changes |
| `year`, `title`, `venue` | `2026`, title, `"ECCV 2026, oral"` |
| `authors` | List of names in order |
| `area` | Human pose and motion, 3D and image generation, Segmentation and saliency, Video, tracking and scenes, Biomedical imaging, or Learning methods |
| `abstract` | Plain text or `""` |
| `links` | List of `{label, url}` |
| `image`, `image_alt` | Path under `images/` and its description, or `null` and `""` |
| `featured` | Homepage position (1 is the large one), or `null` |

## talks and news

- Talk: `date` (`YYYY-MM-DD`), `title`, `speakers`, `note`, `links`.
- News: `date`, `kind` (`Papers`, `People` or `Awards`), `text`. Plain text.

## Rules

- The builder escapes all text, drops links that are not http or https, and stops without output if the data is invalid.
- Emails, accounts, server details and hidden people are never exported.
