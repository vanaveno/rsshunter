UPDATE posts
SET 
    summary = replace(replace(replace(replace(replace(replace(replace(replace(
        regexp_replace(summary, '<[^>]+>', '', 'g'),
        '&mdash;', '—'), '&ndash;', '–'), '&rsquo;', ''''), '&lsquo;', ''''),
        '&ldquo;', '"'), '&rdquo;', '"'), '&nbsp;', ' '), '&amp;', '&'),
    
    content = replace(replace(replace(replace(replace(replace(replace(replace(
        regexp_replace(content, '<[^>]+>', '', 'g'),
        '&mdash;', '—'), '&ndash;', '–'), '&rsquo;', ''''), '&lsquo;', ''''),
        '&ldquo;', '"'), '&rdquo;', '"'), '&nbsp;', ' '), '&amp;', '&'),
    
    tx_summary = replace(replace(replace(replace(replace(replace(replace(replace(
        regexp_replace(tx_summary, '<[^>]+>', '', 'g'),
        '&mdash;', '—'), '&ndash;', '–'), '&rsquo;', ''''), '&lsquo;', ''''),
        '&ldquo;', '"'), '&rdquo;', '"'), '&nbsp;', ' '), '&amp;', '&'),
    
    tx_content = replace(replace(replace(replace(replace(replace(replace(replace(
        regexp_replace(tx_content, '<[^>]+>', '', 'g'),
        '&mdash;', '—'), '&ndash;', '–'), '&rsquo;', ''''), '&lsquo;', ''''),
        '&ldquo;', '"'), '&rdquo;', '"'), '&nbsp;', ' '), '&amp;', '&'),
    
    ai_summary = replace(replace(replace(replace(replace(replace(replace(replace(
        regexp_replace(ai_summary, '<[^>]+>', '', 'g'),
        '&mdash;', '—'), '&ndash;', '–'), '&rsquo;', ''''), '&lsquo;', ''''),
        '&ldquo;', '"'), '&rdquo;', '"'), '&nbsp;', ' '), '&amp;', '&')

WHERE 
    summary LIKE '%<%>%' OR content LIKE '%<%>%' OR tx_summary LIKE '%<%>%' 
    OR tx_content LIKE '%<%>%' OR ai_summary LIKE '%<%>%'
    OR summary LIKE '%&%' OR content LIKE '%&%' OR tx_summary LIKE '%&%'
    OR tx_content LIKE '%&%' OR ai_summary LIKE '%&%';