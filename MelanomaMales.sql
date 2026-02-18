
SELECT ROUND(AVG(smp.b_cell), 2) AS avg_b_cells
FROM sample smp
JOIN subject subj ON smp.subject_id = subj.id
WHERE subj.condition = 'melanoma'
  AND subj.sex = 'M'
  AND subj.response = 'yes'
  AND smp.time_from_treatment_start = 0;
