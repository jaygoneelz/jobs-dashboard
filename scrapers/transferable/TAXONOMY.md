# Transferable-skills taxonomy (design v1, 3 Dec 2026)

This is the design the app uses to turn a CV into suggested UK role families. Matching is keyword and taxonomy based: it is a guide, not a verdict on anyone's suitability.

## Sources and licences

| Source | Used for | Licence / terms |
|---|---|---|
| ESCO v1.2.1, European Commission, via the ESCO API (retrieved 3 Dec 2026) | One reference occupation per role family, its ISCO-08 code, and its essential skills (shown as "what employers look for") | Free reuse under Commission Decision 2011/833/EU. Credit line: *This service uses the ESCO classification of the European Commission.* |
| O*NET 30.3 Database, USDOL/ETA | Cross-reference occupation code per family (US) | CC BY 4.0. *Includes information from the O\*NET 30.3 Database by USDOL/ETA, used under CC BY 4.0. O\*NET® is a trademark of USDOL/ETA.* |
| ONS SOC 2020 Volume 2 coding index (Aug 2026 edition) | UK occupation code for each family, chosen by looking up typical job titles | Open Government Licence v3.0 |
| ONS ASHE 2026 provisional, Table 14.7a (published 22 Oct 2026) | Salary guide: full-time gross annual pay for the family's SOC 2020 unit group | Open Government Licence v3.0 |

## How a CV is read (in the browser only)

1. The CV text is extracted locally (pdf.js for PDF, mammoth for DOCX, or pasted text). Nothing is uploaded.
2. Each of the 35 **skill groups** below has a keyword list. A group counts as present when one of its keywords appears as a whole word or phrase. The matched words are kept as evidence, so the app can say *why*.
3. **Experience** is estimated by adding up non-overlapping date ranges on work lines, skipping education lines. Bands are Entry (under 2 years), Junior/mid (2–5) and Experienced (5+).
4. **Your field** is flagged when a family's job titles appear in the CV's headline or in a dated role heading, so people can tell a *transfer* from their *current* line of work.
5. Only the list of matched skill groups, the evidence words and the experience band are stored (in localStorage). The CV text itself is discarded, and **Remove CV** clears what was stored.

## How a role family is scored

Each family lists **core** skill groups (what a hiring manager expects) and **supporting** ones (which strengthen the case).

- Group credit = 0.5 for one matched keyword, 1.0 for two or more.
- Score = 0.75 × average credit across core groups + 0.25 × average across supporting groups, + 0.15 if the CV shows the family's job title (capped at 1.0).
- **Strong**: score ≥ 0.60 *and* core coverage ≥ 0.75. **Moderate**: ≥ 0.40. **Stretch**: ≥ 0.20. Below 0.20 is hidden.
- **Not shown in your CV** lists the core and supporting groups with no evidence, each with the ESCO essential skills behind it. These are prompts to check, not proof of a gap: the CV may simply not mention them.

## Salary guide

Each family shows the **lower quartile (25th percentile)** of full-time gross annual pay for its SOC 2020 group from ASHE 2026 provisional, plus the median. This describes *everyone* in that occupation group, not new starters, so it is labelled "typical lower end of pay" and never "starting salary". Where ONS suppresses the lower quartile (sample too small), the median is shown with that note. Some groups mix seniorities: product roles code to SOC 2132 *IT managers* and account managers to 3556, so their figures sit high.

## Skill groups (35)

Kind: T = technical, D = domain, X = transversal (ESCO's term for skills that carry across jobs).

| Skill group | Kind | Example keywords | ESCO skills it stands for |
|---|---|---|---|
| Programming | T | python, java, javascript, typescript, c#, c++, golang… | computer programming; use software libraries; use software design patterns; use scripting programming |
| Web front end | T | html, css, react, vue, angular, svelte, frontend… | web programming; use markup languages; style sheet languages; implement front-end website design |
| APIs and back end | T | node.js, nodejs, express, django, flask, fastapi, rest api… | design component interfaces; integrate system components |
| Databases and SQL | T | sql, mysql, postgresql, postgres, sqlite, mongodb, database… | query languages; manage data; data models |
| Data analysis and KPIs | T | excel, pivot tables, google sheets, data analysis, analytics, power bi, tableau… | perform data analysis; track key performance indicators; statistics; use specific data analysis software; interpret current data |
| Testing and QA | T | qa, quality assurance, testing, test cases, bug tracking, bug reports, regression testing… | execute software tests; report test findings; develop ICT test suite; debug software; levels of software testing |
| Version control and delivery | T | git, github, gitlab, perforce, plastic scm, version control, ci/cd… | tools for software configuration management; integrated development environment software; systems development life-cycle |
| Game engines | T | unity, unreal, unreal engine, godot, game engine, gameplay, game development… | digital game creation systems; develop software prototype |
| Game and systems design | D | game design, level design, game designer, systems design, economy design, game economy, balancing… | formulate game rules; create concept of digital game; specify digital game scenes; compose digital game story |
| 3D art and tech art | T | 3d, blender, maya, 3ds max, zbrush, substance painter, substance… | operate 3D computer graphics software; render 3D images; 3D texturing; 3D lighting; use polygonal modelling |
| Graphics programming | T | opengl, directx, vulkan, rendering pipeline, rendering, graphics programming, compute shaders… | render 3D images; execute analytical mathematical calculations |
| VR, AR and XR | T | vr, ar, xr, virtual reality, augmented reality, mixed reality, oculus… | multimedia systems |
| UX and UI design | D | ux, ui, user experience, user interface, figma, adobe xd, wireframes… | design user interface; create website wireframe; utilise methodologies for user centered design; assess users' interaction with ICT applications; ICT accessibility standards |
| Visual and graphic design | T | photoshop, illustrator, after effects, premiere, graphic design, adobe creative suite, canva… | graphics editor software; design graphics |
| Product and requirements | X | roadmap, requirements, user stories, feature specs, specifications, stakeholders, prioritisation… | perform product planning; analyse business requirements; define technical requirements; create project specifications |
| Technical support | D | technical support, it support, helpdesk, help desk, troubleshooting, troubleshoot, ticketing… | provide ICT support; solve ICT system problems; use ICT ticketing system; replicate customer software issues; support ICT system users |
| Writing and documentation | X | documentation, technical writing, wiki, confluence, report writing, manuals, copywriting… | provide technical documentation; write work-related reports; provide written content |
| Customer and guest service | D | customer service, customer experience, guest experience, guests, complaints, complaint handling, front of house… | maintain customer service; handle customer complaints; guarantee customer satisfaction; assist customers; greet guests |
| Client relationships and CRM | D | crm, salesforce, hubspot, account management, client relationships, relationship building, customer retention… | customer relationship management; use customer relationship management software; maintain relationship with customers; build business relationships |
| Sales and revenue | D | sales, selling, sales targets, revenue, upsell, upselling, up-selling… | implement sales strategies; maximise sales revenues; prospect new customers; negotiate price; produce sales reports |
| Team leadership | X | team leader, team lead, supervisor, supervised, supervising, managed a team, line management… | manage staff; train employees; coach employees; schedule shifts; supervise the work of staff on different shifts |
| Operations and compliance | D | operations, stock control, stock takes, stocktake, inventory, ordering, suppliers… | manage stock rotation; execute opening and closing procedures; manage supplies; improve business processes; manage health and safety standards; maintain relationship with suppliers |
| Planning and coordination | X | project management, project coordination, coordinated, coordinating, planning, scheduling, timelines… | project management; manage schedule of tasks; establish daily priorities; manage budgets; ICT project management methodologies |
| Events | D | event planning, events, functions, private dining, weddings, conferences, festivals… | plan events; coordinate events; arrange event needs; monitor event activities |
| Communication and collaboration | X | communication, presentations, presenting, public speaking, liaising, liaised, cross-functional… | use communication techniques; prepare presentation material; ensure cross-department cooperation; listen actively; speak different languages |
| Problem solving | X | problem solving, problem-solving, analytical, critical thinking, root cause, attention to detail, detail-oriented… | create solutions to problems; address problems critically |
| Marketing, content and community | D | marketing, social media, content creation, seo, community management, community manager, discord… | apply social media marketing; plan marketing campaign; develop online community plan; web analytics; content marketing strategy |
| Training and teaching | D | training, trainer, teaching, taught, tutoring, tutor, workshops… | train employees; teach corporate skills; prepare lesson content; adapt teaching to target group |
| Recruitment and HR | D | recruitment, recruiting, hiring, interviewing, interviewed candidates, sourcing, candidates… | carry out recruiting services; recruit employees; interview people; human resource management |
| Office and admin tools | X | administration, administrative, data entry, microsoft office, ms office, microsoft word, outlook… | use microsoft office; perform office routine activities; file documents; maintain professional administration |
| Business analysis | D | business analysis, requirements gathering, process mapping, bpmn, gap analysis, use cases, swot… | perform business analysis; analyse business requirements; interact with users to gather requirements; create flowchart diagram |
| Implementation and integration | D | implementation, integrations, integration, apis, api, sdk, sdks… | integrate system components; define integration strategy; manage ICT system deployment; interpret technical requirements |
| Retail | D | retail, merchandising, visual merchandising, till, tills, pos, point of sale… | advise on merchandise features; oversee promotional sales prices; process payments |
| Budgets and commercial numbers | X | budgeting, p&l, cost control, margins, labour cost, labour costs, gross profit… | control of expenses; manage budgets; manage profitability |
| Food and beverage | D | food and beverage, f&b, barista, bartender, bar staff, cocktails, menu… | supervise food quality; comply with food safety and hygiene; plan menus |

## Role families (27)

| Role family | SOC 2020 | O*NET-SOC | ESCO reference occupation (ISCO) | Core skill groups | Supporting | Lower quartile / median (ASHE 2026) |
|---|---|---|---|---|---|---|
| Software developer (junior) | 2134 Programmers and software development professionals | 15-1252.00 | software developer (2512.3) | Programming, Version control and delivery, Problem solving | Databases and SQL, APIs and back end, Testing and QA, Web front end | £43,509 / £59,862 |
| Web / front-end developer | 2134 Programmers and software development professionals | 15-1254.00 | web developer (2513.5) | Web front end, Programming | UX and UI design, Version control and delivery, APIs and back end, Testing and QA | £43,509 / £59,862 |
| QA / test analyst | 2136 IT quality and testing professionals | 15-1253.00 | ICT test analyst (2519.5) | Testing and QA, Problem solving, Writing and documentation | Programming, Version control and delivery, Game engines | not published / £45,165 |
| Technical / IT support | 3132 IT user support technicians | 15-1232.00 | ICT help desk agent (3512.1) | Technical support, Customer and guest service, Problem solving | Communication and collaboration, Writing and documentation, Version control and delivery | £29,908 / £36,320 |
| Implementation / solutions / integration engineer | 2133 IT business analysts, architects and systems designers | 41-9031.00 | integration engineer (2511.16) | Implementation and integration, Programming, Communication and collaboration | Technical support, Client relationships and CRM, Writing and documentation, APIs and back end | £47,285 / £64,326 |
| Data / insight analyst | 3544 Data analysts | 15-2051.01 | data analyst (2511.2) | Data analysis and KPIs, Databases and SQL, Problem solving | Programming, Communication and collaboration, Business analysis | £34,078 / £41,247 |
| Business analyst | 2431 Management consultants and business analysts | 13-1111.00 | business analyst (2421.1) | Business analysis, Communication and collaboration, Writing and documentation | Data analysis and KPIs, Product and requirements, Planning and coordination | £42,734 / £56,203 |
| Associate product manager / product owner | 2132 IT managers | — (no direct match) | ICT product manager (1330.6) | Product and requirements, Communication and collaboration, Data analysis and KPIs | UX and UI design, Planning and coordination, Game and systems design, Business analysis | £44,526 / £58,086 |
| UX / UI / product designer | 2141 Web design professionals | 15-1255.00 | user interface designer (2513.3) | UX and UI design, Visual and graphic design | Web front end, Product and requirements, Communication and collaboration, Game and systems design | £38,634 / £50,963 |
| Game / gameplay programmer | 2134 Programmers and software development professionals | 15-1252.00 | digital games developer (2513.1) | Game engines, Programming | Graphics programming, VR, AR and XR, 3D art and tech art, Version control and delivery, Testing and QA | £43,509 / £59,862 |
| Game / level / systems designer | 2134 Programmers and software development professionals | 15-1255.01 | digital games designer (2166.7) | Game and systems design, Game engines | Data analysis and KPIs, Writing and documentation, Product and requirements, Testing and QA | £43,509 / £59,862 |
| Technical artist / 3D / visualisation | 2142 Graphic and multimedia designers | 27-1014.00 | 3D modeller (2166.1) | 3D art and tech art, Visual and graphic design | Game engines, Graphics programming, VR, AR and XR, Programming | £28,827 / £35,703 |
| Technical writer / content designer | 3412 Authors, writers and translators | 27-3042.00 | technical communicator (2641.4.4) | Writing and documentation, Communication and collaboration | UX and UI design, Technical support, Product and requirements | £33,584 / £41,250 |
| Customer success | 3549 Business associate professionals n.e.c. | — (no direct match) | customer experience manager (2431.8) | Client relationships and CRM, Customer and guest service, Communication and collaboration | Technical support, Data analysis and KPIs, Training and teaching, Problem solving | £31,000 / £39,007 |
| Account management | 3556 Sales accounts and business development managers | 41-3091.00 | sales account manager (1420.3) | Client relationships and CRM, Sales and revenue, Communication and collaboration | Customer and guest service, Budgets and commercial numbers, Data analysis and KPIs | £44,139 / £58,743 |
| Customer service / contact centre | 7219 Customer service occupations n.e.c. | 43-4051.00 | call centre agent (5244.1) | Customer and guest service, Communication and collaboration | Problem solving, Office and admin tools, Client relationships and CRM | £25,673 / £28,761 |
| Sales / business development (SDR, BDR) | 3552 Business sales executives | 41-3091.00 | commercial sales representative (3322.1) | Sales and revenue, Communication and collaboration | Client relationships and CRM, Customer and guest service, Data analysis and KPIs | £32,359 / £41,694 |
| Operations / project coordinator | 3543 Project support officers | 13-1082.00 | operations manager (1321.1.3) | Planning and coordination, Operations and compliance, Communication and collaboration | Office and admin tools, Data analysis and KPIs, Team leadership, Budgets and commercial numbers | £29,880 / £36,740 |
| Events coordinator | 3557 Events managers and organisers | 13-1121.00 | event manager (3332.2) | Events, Planning and coordination, Customer and guest service | Budgets and commercial numbers, Marketing, content and community, Food and beverage, Team leadership | £28,303 / £33,987 |
| Restaurant / hospitality manager | 1222 Restaurant and catering establishment managers and proprietors | 11-9051.00 | restaurant manager (1412.1) | Team leadership, Food and beverage, Operations and compliance | Budgets and commercial numbers, Customer and guest service, Recruitment and HR, Sales and revenue | £29,602 / £33,972 |
| Hospitality supervisor / team leader | 9261 Bar and catering supervisors | 35-1012.00 | head waiter/head waitress (5131.2.1) | Customer and guest service, Food and beverage, Team leadership | Operations and compliance, Sales and revenue, Training and teaching | £24,152 / £26,998 |
| Retail supervisor / store team leader | 7132 Sales supervisors - retail and wholesale | 41-1011.00 | shop supervisor (5222.1) | Retail, Customer and guest service, Team leadership | Operations and compliance, Sales and revenue, Budgets and commercial numbers | £27,171 / £31,396 |
| Office / admin coordinator | 4159 Other administrative occupations n.e.c. | 43-6014.00 | administrative assistant (3343.1) | Office and admin tools, Communication and collaboration, Planning and coordination | Customer and guest service, Writing and documentation, Data analysis and KPIs | £25,846 / £29,803 |
| Recruitment / HR coordinator | 3571 Human resources and industrial relations officers | 13-1071.00 | recruitment consultant (2423.7) | Recruitment and HR, Communication and collaboration, Office and admin tools | Sales and revenue, Client relationships and CRM, Planning and coordination | £30,292 / £36,612 |
| Marketing / community / content executive | 3554 Marketing associate professionals | 13-1161.00 | marketing assistant (2431.10.3) | Marketing, content and community, Communication and collaboration | Visual and graphic design, Data analysis and KPIs, Writing and documentation, Events | £29,000 / £35,000 |
| Trainer / learning and development | 3574 Other vocational and industrial trainers | 13-1151.00 | corporate trainer (2424.2) | Training and teaching, Communication and collaboration | Writing and documentation, Team leadership, Planning and coordination | £30,342 / £38,380 |
| Logistics / supply chain coordinator | 4134 Transport and distribution clerks and assistants | 13-1081.00 | logistics analyst (2141.6) | Operations and compliance, Planning and coordination, Data analysis and KPIs | Office and admin tools, Communication and collaboration, Budgets and commercial numbers | £28,808 / £35,618 |

Job titles per family (used to match live adverts and to spot "your field") are in `docs/taxonomy/taxonomy.json`. A few titles are too generic to place an advert on their own: "assistant manager", "general manager", "operations manager", "supervisor", "team leader", "administrator" and "planner". An advert with one of these only joins a family when its title also names the sector (for example "Restaurant Assistant Manager", "Retail Team Leader" or "Demand Planner"). IT administrator roles are excluded from office admin. The rule is `SECTOR` in `scraper/update.py`.

## Known limits

- Keyword matching misses skills described in unusual words, and can't judge depth (one mention of Python counts the same as five years of it).
- Soft skills only count when the CV names them ("communication", "team leader"), so some real strengths show up as "not shown".
- ESCO is an EU classification and O\*NET a US one. UK fit comes from the SOC 2020 code and ASHE pay; ESCO and O\*NET are there to document the skills.
- ASHE figures are provisional until ONS publishes the revised 2026 tables (October 2027).
