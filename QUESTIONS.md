# SlideShift: 100 Questions

Questions about where SlideShift is going. Things the repo already answers
(PDF and PPTX input, HTML output, the three output modes) are left out.

## Goal and users

1. Who is the main user: the lecturer, the student, or the university?
2. Who uploads the slides, and who views the result?
3. Is the output used live in class, for self study at home, or both?
4. What should a student be able to do with the result that they can't do with the PDF?
5. What does "outdated" mean to you: ugly design, old content, a format that can't be interacted with, or all three?
6. Is there one real lecturer or course you are building this for first?
7. What would make Dr. Mohanna say the main feature "works well"?
8. What would make a lecturer stop using it after one try?
9. Is SlideShift a converter or a teaching assistant?
10. In one sentence, what is the single main feature?

## Input slides

11. Which decks are in your test set right now, and from which subjects?
12. How many slides does a typical deck have?
13. What share of your decks are PDF and what share are PPTX?
14. Do any decks come from scanned paper, with no text layer?
15. Do you need to handle Arabic or other right to left text?
16. Mixed Arabic and English on one slide?
17. How common are equations in your target courses?
18. How common are diagrams drawn with PowerPoint shapes?
19. How common are tables, and how big do they get?
20. Do decks have speaker notes worth using?
21. Do decks have animations or slide builds that carry meaning?
22. Do you need embedded videos or audio kept?

## What "interactive" means

23. Name the three interactive components you'd keep if you could only have three.
24. Should quizzes be graded, or just reveal the answer?
25. Should quiz results be saved anywhere?
26. Do you want flashcards, timelines, steppers or tabs, and which matter most?
27. Should diagrams become clickable, so each part explains itself?
28. Should charts become live charts with hover values?
29. Should code on slides become runnable?
30. Should students be able to ask questions about a slide?
31. Is a scrolling page or a slide view the default for students?
32. Should the original slide order always be kept?
33. How much new content may the model add, such as examples or summaries?
34. Should added content always be visually marked as AI written?
35. Is there interactivity you've explicitly decided against?

## Faithfulness to the original

36. Is dropping a sentence from the original ever acceptable?
37. Is rewording acceptable, or must slide text stay word for word?
38. May the model fix typos or factual errors in the original?
39. How should it handle content it doesn't understand?
40. What happens to an equation it can't read?
41. Should every figure from the original appear in the output?
42. May figures be resized, recropped or moved?
43. How do you measure that nothing important was lost?
44. What closeness score counts as a pass, and why that number?
45. Should the lecturer see a diff between original and output?
46. Should footers, page numbers and logos be kept or removed?
47. What should happen to slides that are only a title?

## Branding and design

48. Does each university or course bring its own brand colors?
49. Do you need fonts that match the university's brand?
50. Should a lecturer upload a logo?
51. Is four locked theme colors enough, or do you need more?
52. Does it need to meet an accessibility level like WCAG AA?
53. Dark mode for students?
54. Must it print well?
55. Which screen matters most: phone, laptop or projector?

## Model and cost

56. What is your budget per deck?
57. What is the most a lecturer would wait for one deck?
58. Which models do you still plan to try?
59. Is a free model a requirement for the final product?
60. Do you want a fallback model when the first one fails?
61. One model call per slide, or one per deck?
62. How much nearby slide context helps, from what you've seen?
63. Should images go to the model, or only text?
64. How many repair attempts are acceptable before giving up?
65. Do you want the same deck to give the same output every time?
66. Would you cache results so re-running a deck is free?

## Checks and evaluation

67. Which of the instructor's three failures still happen today, if any?
68. What new failure have you seen most often recently?
69. How many decks are in your evaluation set, and how many do you need?
70. Do you have human ratings, or only automatic checks?
71. Who would rate outputs: you two, lecturers, students?
72. What is your baseline to compare against: the original PDF, raw HTML mode, another tool?
73. Which metric do you most want to show in the final report?
74. Is the layout check reliable, or does it flag false failures?
75. How do you detect overlapping diagrams in lesson mode?
76. Do you test on phone widths in the layout check?
77. Do you track failure rate per model in the runs CSV?
78. How do you test checks without calling a real model?
79. Is there a failure you know about but have no test for yet?
80. What would a good results table look like at the end of the semester?

## Lecturer workflow

81. Can a lecturer edit the output after generation?
82. Should edits go through the JSON plan or directly on the page?
83. Can a lecturer regenerate just one slide or section?
84. Should a lecturer approve before students see it?
85. When a lecturer updates the original deck, what happens to the output?
86. How do you plan to collect the lecturer rating that isn't built yet?
87. Should the tool explain why it made each choice?
88. Would lecturers want a report of what failed checks?

## Product and integration

89. When do you start copying the pipeline into the FastAPI backend?
90. Which lab settings will the product hide, and which will it expose?
91. How are generated pages shared: link, LMS embed, file download?
92. Does it need Moodle or another LMS integration?
93. Is PPTX output still a goal this semester?
94. Do you need user accounts, or one shared instance?
95. Where will it be hosted for the demo?

## Safety, privacy and deliverables

96. Can slides contain student names or grades you must protect?
97. Is sending university slides to an outside model allowed?
98. What prompt injection risk from a deck worries you most?
99. When is the final demo, and what must work by then?
100. Which course deliverable is weakest right now: the failure matrix, the threat model or the evaluation plan?
