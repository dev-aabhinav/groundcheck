# Labelling guidelines: site type

Each item is one real URL taken from the references of a public dataset
(AttributionBench, Apache-2.0). The label says what **kind of publisher** the
page comes from. It is not a judgement of whether the page is accurate.

Label from what the site is, using general knowledge and the URL itself. Do
**not** look at GroundCheck's rule lists or its output while labelling: the
point of the set is to measure those lists.

| Label | Use it for | Examples of the kind |
|---|---|---|
| `official` | Government bodies at any level, public agencies, courts, and intergovernmental organisations, whatever the domain ending | a ministry site, a city council, a UN agency, a public body on `.org.uk` |
| `academic` | Universities and their departments or staff pages, research institutes, scholarly journals and publishers, preprint servers, university repositories, open textbooks from universities | a `.edu` department page, a journal article page |
| `encyclopedia` | General or subject encyclopedias, including copies (mirrors) of one | an online encyclopedia entry |
| `news` | News organisations with an editorial staff: national, international or long-running local newspapers, broadcasters, wire services, established online news outlets | a regional daily paper, a TV network's news site |
| `forum` | Discussion boards and question-and-answer sites | a Q&A site thread |
| `social_media` | Social networks, video platforms, and sites where anyone uploads documents or slides | a social post, an uploaded slide deck |
| `blog` | A blog platform, or a page that presents itself as a blog: a company blog section, or a personal blog | `/blog/` posts, a personal blog |
| `satire` | Sites that publish satire or parody as their main content | a satire "newspaper" |
| `other` | Everything else: companies (product, service, marketing pages), charities and associations, personal or hobby sites that are not blogs, content farms, shops, unknown sites | a law firm page, a charity's info page |

Rules of thumb:

- One label per item. If two fit, use the first one in the table order
  (official before academic, and so on), except that `satire` wins over all.
- A niche trade or health "news" site run by a company is `other`, not `news`,
  unless it is an established news organisation.
- When unsure between `blog` and `other` for a company page, use `blog` only if
  the URL or page presents it as a blog (or it is plainly a personal blog).
- Add a short `note` when the label needed a judgement call.
