# Permission matrix (defaults)

Deny by default. Data scope applies on top: student = own records; parent = approved linked children; teacher = students in assigned courses; HOD = own department.

| Permission | SA | 2nd | Tea | Stu | Par | Lib | Emp | HOD | War |
|---|---|---|---|---|---|---|---|---|---|
| Create, activate and edit accounts (`users.manage`) | ✓ | ✓ |  |  |  |  |  |  |  |
| Change the permission matrix (`roles.manage`) | ✓ |  |  |  |  |  |  |  |  |
| Search the audit log (`audit.view`) | ✓ |  |  |  |  |  |  |  |  |
| Settings, backup and export (`system.manage`) | ✓ |  |  |  |  |  |  |  |  |
| Departments, programmes and sessions (`structure.manage`) | ✓ | ✓ |  |  |  |  |  |  |  |
| View student profiles (scoped) (`students.view`) | ✓ | ✓ | ✓ | ✓ | ✓ |  |  | ✓ |  |
| Create, edit and archive students (`students.manage`) | ✓ | ✓ |  |  |  |  |  |  |  |
| Verify parent-student links (`parents.link`) | ✓ | ✓ |  |  |  |  |  |  |  |
| Manage staff records (`staff.manage`) | ✓ | ✓ |  |  |  |  |  |  |  |
| View and update own staff profile (`staff.self`) | ✓ | ✓ | ✓ |  |  | ✓ | ✓ | ✓ | ✓ |
| View courses (`courses.view`) | ✓ | ✓ | ✓ | ✓ |  |  |  | ✓ |  |
| Create courses and enrol students (`courses.manage`) | ✓ | ✓ |  |  |  |  |  | ✓ |  |
| View attendance (scoped) (`attendance.view`) | ✓ | ✓ | ✓ | ✓ | ✓ |  |  | ✓ |  |
| Record attendance for assigned classes (`attendance.record`) | ✓ | ✓ | ✓ |  |  |  |  |  |  |
| Decide attendance corrections (`attendance.approve`) | ✓ | ✓ |  |  |  |  |  | ✓ |  |
| View published results (scoped) (`results.view`) | ✓ | ✓ | ✓ | ✓ | ✓ |  |  | ✓ |  |
| Create exams, enter and submit marks (`results.enter`) |  |  | ✓ |  |  |  |  |  |  |
| HOD review of results (`results.recommend`) |  |  |  |  |  |  |  | ✓ |  |
| Final approval and publication (`results.approve`) | ✓ | ✓ |  |  |  |  |  |  |  |
| View fee records (scoped) (`fees.view`) | ✓ | ✓ |  | ✓ | ✓ |  |  |  |  |
| Issue fees and record payments (`fees.manage`) | ✓ | ✓ |  |  |  |  |  |  |  |
| Concessions and voiding receipts (`fees.adjust`) | ✓ |  |  |  |  |  |  |  |  |
| Browse catalogue and own loans (`library.view`) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Catalogue, issue and return (`library.manage`) | ✓ | ✓ |  |  |  | ✓ |  |  |  |
| View own hostel allocation (`hostel.view`) |  |  |  | ✓ | ✓ |  |  |  |  |
| Rooms, allocation and transfers (`hostel.manage`) | ✓ | ✓ |  |  |  |  |  |  | ✓ |
| Read notices (`announce.view`) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Publish notices (`announce.manage`) | ✓ | ✓ |  |  |  |  |  | ✓ |  |
| Operational reports and export (`reports.view`) | ✓ | ✓ | ✓ |  |  | ✓ |  | ✓ | ✓ |
| Ask the information assistant (`ai.use`) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Approve assistant documents (`ai.manage`) | ✓ | ✓ |  |  |  |  |  |  |  |

Draft for the college and supervisor to approve (PRD Appendix C).
