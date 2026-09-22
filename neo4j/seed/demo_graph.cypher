// Demo Machine Learning course knowledge graph (section 37 of the spec).
// Applied by scripts/seed/seed_demo_data.py; kept here as a readable,
// re-runnable reference of exactly what the seed script creates.

MERGE (probability:Concept {id: 'probability', course_id: 'ml101'}) SET probability.name = 'Probability'
MERGE (cond_prob:Concept {id: 'conditional_probability', course_id: 'ml101'}) SET cond_prob.name = 'Conditional Probability'
MERGE (bayes:Concept {id: 'bayes_theorem', course_id: 'ml101'}) SET bayes.name = 'Bayes Theorem'
MERGE (naive_bayes:Concept {id: 'naive_bayes', course_id: 'ml101'}) SET naive_bayes.name = 'Naive Bayes'
MERGE (linreg:Concept {id: 'linear_regression', course_id: 'ml101'}) SET linreg.name = 'Linear Regression'
MERGE (logreg:Concept {id: 'logistic_regression', course_id: 'ml101'}) SET logreg.name = 'Logistic Regression'
MERGE (dtree:Concept {id: 'decision_trees', course_id: 'ml101'}) SET dtree.name = 'Decision Trees'
MERGE (svm:Concept {id: 'svm', course_id: 'ml101'}) SET svm.name = 'SVM'
MERGE (nn:Concept {id: 'neural_networks', course_id: 'ml101'}) SET nn.name = 'Neural Networks'

MERGE (probability)-[:PREREQUISITE_OF]->(cond_prob)
MERGE (cond_prob)-[:PREREQUISITE_OF]->(bayes)
MERGE (bayes)-[:PREREQUISITE_OF]->(naive_bayes)
MERGE (linreg)-[:RELATED_TO]->(logreg)
MERGE (dtree)-[:RELATED_TO]->(svm);
