"""Script to programmatically generate realistic synthetic university policy PDFs."""
from pathlib import Path
import pymupdf  # fitz

SAMPLE_DIR = Path(__file__).resolve().parent / "sample_policies"
SAMPLE_DIR.mkdir(parents=True, exist_ok=True)


def _write_pages(pdf_path: Path, title: str, chapters: list):
    """Create a multi-page PDF from (chapter_title, body_text) pairs."""
    doc = pymupdf.open()
    for chapter_title, body in chapters:
        page = doc.new_page()
        page.insert_text((50, 60), title, fontsize=13, fontname="helv")
        page.insert_text((50, 85), chapter_title, fontsize=11, fontname="helv")
        page.insert_textbox(pymupdf.Rect(50, 110, 540, 780), body, fontsize=10, fontname="helv")
    doc.save(str(pdf_path))
    doc.close()
    print(f"Created: {pdf_path}")


def create_academic_regulations_pdf():
    pdf_path = SAMPLE_DIR / "academic_regulations_2025.pdf"
    _write_pages(
        pdf_path,
        "METROPOLITAN UNIVERSITY - ACADEMIC REGULATIONS 2025",
        [
            (
                "CHAPTER 1: ATTENDANCE REQUIREMENTS & CONDONATION",
                (
                    "Section 1.1: Mandatory Attendance Requirement\n"
                    "Every registered undergraduate and graduate student must maintain a minimum attendance of 75% "
                    "in each registered course during the semester to be eligible to appear for the semester end examinations.\n\n"
                    "Section 1.2: Condonation of Attendance Shortage\n"
                    "Students having an overall attendance between 65% and 74.9% may apply for attendance condonation solely "
                    "on valid medical grounds or sanctioned university extracurricular representation. All medical applications "
                    "must be accompanied by verified medical certificates and submitted to the Office of the Dean of Academic Affairs "
                    "within seven working days of returning to campus.\n\n"
                    "Section 1.3: Attendance Shortage Disqualification\n"
                    "Any student whose attendance falls below 65% in any registered course is strictly disqualified from sitting "
                    "for the final semester examination in that subject. Such students will be awarded an 'FA' (Failed due to Attendance) "
                    "grade and must mandatorily re-register for the course in a subsequent academic semester."
                ),
            ),
            (
                "CHAPTER 2: EXAMINATION GRADING & ACADEMIC PROBATION",
                (
                    "Section 2.1: 10-Point Grading Framework\n"
                    "Academic performance is assessed using a 10-point Cumulative Grade Point Average (CGPA) system. "
                    "A minimum pass mark of 40% in continuous internal evaluation (CIE) and 40% in semester end evaluation (SEE) "
                    "is required to earn course credits.\n\n"
                    "Section 2.2: Academic Probation Regulations\n"
                    "A student whose semester grade point average (SGPA) falls below 2.00 at the conclusion of any semester "
                    "shall be placed on formal Academic Probation. Students on academic probation are restricted from holding "
                    "leadership positions in student organizations and must participate in mandatory academic tutoring sessions.\n\n"
                    "Section 2.3: Examination Malpractice & Disciplinary Penalties\n"
                    "Possession of unauthorized electronic devices, cheat sheets, or unauthorized consultation during examinations "
                    "is classified as Category A Examination Malpractice. Confirmed malpractice cases will result in immediate "
                    "cancellation of all examinations in the current session and potential suspension for one full academic year.\n\n"
                    "Section 2.4: Reporting Academic Misconduct\n"
                    "Any student, faculty member, or invigilator who observes examination malpractice or academic policy violation "
                    "must report the incident in writing to the Controller of Examinations within 24 hours. Anonymous reports may "
                    "be submitted through the Academic Integrity Portal. Retaliation against good-faith reporters is prohibited."
                ),
            ),
        ],
    )


def create_hostel_regulations_pdf():
    pdf_path = SAMPLE_DIR / "hostel_code_of_conduct.pdf"
    _write_pages(
        pdf_path,
        "UNIVERSITY RESIDENTIAL SERVICES - HOSTEL CODE OF CONDUCT",
        [
            (
                "CHAPTER 1: HOSTEL ENTRY, EXIT & CURFEW REGULATIONS",
                (
                    "Rule 1.1: Curfew Hours and Gate Closure\n"
                    "Hostel main gates are strictly locked at 10:00 PM on Sunday through Thursday, and at 10:30 PM on "
                    "Friday and Saturday nights. All resident students are required to biometric scan their entry before gate closure.\n\n"
                    "Rule 1.2: Late Entry Protocol and Penalties\n"
                    "Students arriving at the hostel premises after 10:00 PM must record their identity, room number, arrival time, "
                    "and explanation in the Resident Late Arrival Logbook. Accumulating more than three unexcused late arrivals in a "
                    "single academic semester will trigger formal notification to local guardians and a non-refundable administrative "
                    "fine of $50.\n\n"
                    "Rule 1.3: Overnight Leave and Night-Out Procedures\n"
                    "Students desiring to stay outside the university hostel overnight must submit an electronic Night-Out Request "
                    "through the University Hostel Portal at least 24 hours prior to departure. Parental confirmation via verified "
                    "email or SMS is mandatory before departure approval is granted by the Chief Warden."
                ),
            ),
            (
                "CHAPTER 2: VISITOR POLICY & PROHIBITED SUBSTANCES",
                (
                    "Rule 2.1: Visitor Restrictions and Lounge Access\n"
                    "Day scholars, non-residents, and opposite-gender visitors are strictly prohibited from entering individual "
                    "student dormitory rooms at all times. Visitors may only be received in designated Common Reception Lounges "
                    "between 4:00 PM and 7:00 PM daily, after producing valid government-issued photographic identification.\n\n"
                    "Rule 2.2: Prohibited Substances and Hazardous Appliances\n"
                    "The possession, sale, consumption, or storage of alcoholic beverages, tobacco products, vaping devices, "
                    "and illicit drugs is strictly prohibited on all university residential premises. Furthermore, heavy electrical "
                    "appliances including induction cookers, electric immersion heaters, and portable air conditioners are forbidden "
                    "due to dormitory electrical safety regulations. Violators face immediate expulsion from university housing.\n\n"
                    "Rule 2.3: Reporting Hostel Code Violations\n"
                    "Residents must report hostel policy violations, unsafe conditions, or prohibited substance use to the Floor "
                    "Warden or Chief Warden immediately. Emergency incidents may also be reported to Campus Security at extension "
                    "911. A written incident report must be filed within 48 hours for formal disciplinary action."
                ),
            ),
        ],
    )


def create_scholarship_guidelines_pdf():
    pdf_path = SAMPLE_DIR / "scholarship_guidelines_2025.pdf"
    _write_pages(
        pdf_path,
        "OFFICE OF FINANCIAL AID - SCHOLARSHIP GUIDELINES",
        [
            (
                "CHAPTER 1: INSTITUTIONAL SCHOLARSHIP ELIGIBILITY & AWARDS",
                (
                    "Policy 1.1: University Merit Scholarship Scheme\n"
                    "Full tuition waivers (100% scholarship) are awarded to undergraduate students who achieve a minimum "
                    "Cumulative Grade Point Average (CGPA) of 3.85 on a 4.0 scale, completed at least 15 credits per semester, "
                    "and have zero disciplinary reprimands. Partial tuition waivers (50% scholarship) are granted to students "
                    "maintaining a CGPA between 3.65 and 3.84.\n\n"
                    "Policy 1.2: Need-Based Financial Assistance\n"
                    "Students from families with an annual gross household income below $35,000 are eligible to apply for "
                    "Need-Based Financial Assistance, covering up to 75% of tuition fees and subsidized campus meal plans.\n\n"
                    "Policy 1.3: Application Submission Window\n"
                    "All scholarship and financial aid applications must be completed electronically via the University Student "
                    "Financial Portal between August 1 and September 15 annually. Late submissions, incomplete documentation, or "
                    "falsified income statements will result in permanent disqualification from all financial assistance programs.\n\n"
                    "Policy 1.4: Reporting Scholarship Fraud\n"
                    "Suspected falsification of income documents, grade manipulation, or other scholarship policy violations must "
                    "be reported to the Office of Financial Aid Integrity Unit. Reports may be filed online or in person at the "
                    "Financial Aid Office. Verified fraud results in immediate scholarship revocation and academic disciplinary referral."
                ),
            ),
        ],
    )


def create_student_code_of_conduct_pdf():
    """Digital (text-layer) Student Code covering reporting of policy violations."""
    pdf_path = SAMPLE_DIR / "student_code_of_conduct.pdf"
    _write_pages(
        pdf_path,
        "METROPOLITAN UNIVERSITY - STUDENT CODE OF CONDUCT",
        [
            (
                "CHAPTER 1: STANDARDS OF STUDENT CONDUCT",
                (
                    "Article 1.1: Purpose and Scope\n"
                    "This Student Code of Conduct establishes behavioral expectations for all enrolled students on campus, "
                    "in university housing, during university-sponsored events, and in online academic environments.\n\n"
                    "Article 1.2: Prohibited Conduct\n"
                    "Prohibited conduct includes academic dishonesty, harassment, discrimination, vandalism, unauthorized "
                    "access to university systems, substance abuse on campus, and any act that endangers the safety of the "
                    "university community. Violations may result in warning, probation, suspension, or expulsion.\n\n"
                    "Article 1.3: Rights of Students\n"
                    "Students accused of misconduct are entitled to written notice of charges, an opportunity to respond, "
                    "and a fair hearing before the Student Conduct Board. Students may bring an advisor to any formal hearing."
                ),
            ),
            (
                "CHAPTER 2: PROCEDURE FOR REPORTING A POLICY VIOLATION",
                (
                    "Article 2.1: How to Report a Policy Violation\n"
                    "Any student, faculty member, staff member, or visitor who becomes aware of a policy violation should "
                    "report it promptly. The official procedure for reporting a policy violation is as follows:\n\n"
                    "Step 1: Submit a written incident report through the University Integrity Portal or deliver a signed "
                    "statement to the Office of Student Affairs within seven (7) calendar days of discovering the incident.\n"
                    "Step 2: Include the date, time, location, names of persons involved, and a factual description of the "
                    "alleged violation. Supporting evidence such as screenshots, photographs, or witness statements may be attached.\n"
                    "Step 3: The Dean of Student Affairs (or designee) acknowledges receipt within three (3) working days and "
                    "assigns an Investigating Officer.\n"
                    "Step 4: The Investigating Officer interviews relevant parties and issues a preliminary findings report "
                    "within fifteen (15) working days.\n"
                    "Step 5: If charges are sustained, the matter proceeds to the Student Conduct Board for a formal hearing. "
                    "The complainant and respondent are notified of the hearing date at least five (5) working days in advance.\n\n"
                    "Article 2.2: Emergency and Confidential Reporting\n"
                    "Threats to immediate safety must be reported to Campus Security or local emergency services first. "
                    "Confidential counseling resources are available through the Student Wellness Center for reporters who "
                    "wish to discuss an incident before filing a formal complaint. Anonymous reports are accepted through "
                    "the Integrity Portal but may limit the university's ability to investigate fully.\n\n"
                    "Article 2.3: Non-Retaliation\n"
                    "Retaliation against any person who reports a policy violation in good faith, or who participates in an "
                    "investigation, is itself a serious violation of this Code and will result in separate disciplinary action."
                ),
            ),
            (
                "CHAPTER 3: DISCIPLINARY SANCTIONS",
                (
                    "Article 3.1: Range of Sanctions\n"
                    "Sanctions for confirmed policy violations may include: written warning, educational workshop, community "
                    "service, disciplinary probation, loss of privileges, suspension for one or more semesters, or permanent "
                    "expulsion from the university.\n\n"
                    "Article 3.2: Appeals\n"
                    "A student found responsible for a policy violation may appeal the decision in writing to the Provost "
                    "within ten (10) working days of the Conduct Board decision. Appeals are limited to procedural error, "
                    "new evidence unavailable at the time of hearing, or a sanction that is substantially disproportionate "
                    "to the offense."
                ),
            ),
        ],
    )


if __name__ == "__main__":
    create_academic_regulations_pdf()
    create_hostel_regulations_pdf()
    create_scholarship_guidelines_pdf()
    create_student_code_of_conduct_pdf()
    print("All sample policy documents generated successfully.")
