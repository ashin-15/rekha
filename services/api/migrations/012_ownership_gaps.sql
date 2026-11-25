ALTER TABLE issue_reviews DROP CONSTRAINT issue_reviews_issue_kind_check;
ALTER TABLE issue_reviews ADD CONSTRAINT issue_reviews_issue_kind_check
    CHECK (issue_kind IN ('conflict', 'freshness', 'edge_review', 'ownership_gap'));
