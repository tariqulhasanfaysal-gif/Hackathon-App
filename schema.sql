USE hackathon_db;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS Contribution, Sponsor, Expense, Borrows, Inventory_Item,
  Works, Volunteer_Shift, Attends, Session, Occupies, Booking, Venue_Area,
  Award_Judge, Award, Certificate, Score, Submission, Project_Language, Project,
  Incident, Judge, Volunteer, Admin, Organizer, Participant, Team, `User`;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. Users, Roles & Incidents
CREATE TABLE `User` (
    id INT PRIMARY KEY,
    email VARCHAR(150) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(30) NOT NULL,
    CHECK (id BETWEEN 100000 AND 999999),
    CHECK (role IN ('participant', 'organizer', 'admin', 'volunteer', 'judge'))
) ENGINE=InnoDB;

CREATE TABLE Team (
    team_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE Participant (
    user_id INT PRIMARY KEY,
    phone_number VARCHAR(20) NOT NULL UNIQUE,
    institution VARCHAR(150) NOT NULL,
    team_id INT NULL,
    FOREIGN KEY (user_id) REFERENCES `User`(id) ON DELETE CASCADE,
    FOREIGN KEY (team_id) REFERENCES Team(team_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE Organizer (
    Organizer_id INT PRIMARY KEY,
    department VARCHAR(120) NULL,
    FOREIGN KEY (Organizer_id) REFERENCES `User`(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Admin (
    Admin_id INT PRIMARY KEY,
    admin_name VARCHAR(120) NOT NULL,
    FOREIGN KEY (Admin_id) REFERENCES `User`(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Volunteer (
    volunteer_id INT PRIMARY KEY,
    volunteer_code VARCHAR(30) UNIQUE,
    FOREIGN KEY (volunteer_id) REFERENCES `User`(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Judge (
    judge_id INT PRIMARY KEY,
    organization VARCHAR(150) NULL,
    expertise VARCHAR(150) NULL,
    FOREIGN KEY (judge_id) REFERENCES `User`(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Incident (
    incident_id INT AUTO_INCREMENT PRIMARY KEY,
    severity VARCHAR(30) NOT NULL,
    reported_by INT NOT NULL,
    FOREIGN KEY (reported_by) REFERENCES `User`(id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE Volunteer_Shift (
    shift_id INT AUTO_INCREMENT PRIMARY KEY,
    capacity INT NOT NULL,
    CHECK (capacity > 0)
) ENGINE=InnoDB;

CREATE TABLE Works (
    shift_id INT NOT NULL,
    volunteer_id INT NOT NULL,
    PRIMARY KEY (shift_id, volunteer_id),
    FOREIGN KEY (shift_id) REFERENCES Volunteer_Shift(shift_id) ON DELETE CASCADE,
    FOREIGN KEY (volunteer_id) REFERENCES Volunteer(volunteer_id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 2. Projects, Submissions, Judging & Awards
CREATE TABLE Project (
    project_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(150) NOT NULL,
    team_id INT NOT NULL UNIQUE,
    FOREIGN KEY (team_id) REFERENCES Team(team_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Project_Language (
    project_id INT NOT NULL,
    programming_language VARCHAR(50) NOT NULL,
    PRIMARY KEY (project_id, programming_language),
    FOREIGN KEY (project_id) REFERENCES Project(project_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Submission (
    submission_id INT AUTO_INCREMENT PRIMARY KEY,
    repo_url VARCHAR(255) NOT NULL,
    project_id INT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES Project(project_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Score (
    judge_id INT NOT NULL,
    submission_id INT NOT NULL,
    score DECIMAL(5,2) NOT NULL,
    PRIMARY KEY (judge_id, submission_id),
    FOREIGN KEY (judge_id) REFERENCES Judge(judge_id) ON DELETE CASCADE,
    FOREIGN KEY (submission_id) REFERENCES Submission(submission_id) ON DELETE CASCADE,
    CHECK (score >= 0 AND score <= 100)
) ENGINE=InnoDB;

CREATE TABLE Certificate (
    certificate_id INT AUTO_INCREMENT PRIMARY KEY,
    participant_id INT NOT NULL,
    FOREIGN KEY (participant_id) REFERENCES Participant(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Award (
    award_id INT AUTO_INCREMENT PRIMARY KEY,
    award_name VARCHAR(120) NOT NULL,
    team_id INT NOT NULL,
    FOREIGN KEY (team_id) REFERENCES Team(team_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Award_Judge (
    award_id INT NOT NULL,
    judge_id INT NOT NULL,
    PRIMARY KEY (award_id, judge_id),
    FOREIGN KEY (award_id) REFERENCES Award(award_id) ON DELETE CASCADE,
    FOREIGN KEY (judge_id) REFERENCES Judge(judge_id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 3. Venues, Bookings, Sessions, Inventory & Finance
CREATE TABLE Venue_Area (
    venue_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE Booking (
    booking_id INT AUTO_INCREMENT PRIMARY KEY,
    start_at DATETIME NOT NULL,
    team_id INT NOT NULL,
    venue_id INT NOT NULL,
    organizer_id INT NOT NULL,
    UNIQUE KEY uq_booking_venue_slot (venue_id, start_at),
    FOREIGN KEY (team_id) REFERENCES Team(team_id) ON DELETE CASCADE,
    FOREIGN KEY (venue_id) REFERENCES Venue_Area(venue_id) ON DELETE CASCADE,
    FOREIGN KEY (organizer_id) REFERENCES Organizer(Organizer_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE Occupies (
    team_id INT NOT NULL,
    venue_id INT NOT NULL,
    checkin_time DATETIME NOT NULL,
    checkout_time DATETIME NULL,
    PRIMARY KEY (team_id, venue_id, checkin_time),
    FOREIGN KEY (team_id) REFERENCES Team(team_id) ON DELETE CASCADE,
    FOREIGN KEY (venue_id) REFERENCES Venue_Area(venue_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Session (
    session_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(150) NOT NULL,
    start_at DATETIME NULL,
    venue_id INT NULL,
    sponsor_id INT NULL,
    organizer_id INT NOT NULL,
    FOREIGN KEY (venue_id) REFERENCES Venue_Area(venue_id) ON DELETE SET NULL,
    FOREIGN KEY (sponsor_id) REFERENCES Sponsor(sponsor_id) ON DELETE SET NULL,
    FOREIGN KEY (organizer_id) REFERENCES Organizer(Organizer_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE Attends (
    participant_id INT NOT NULL,
    session_id INT NOT NULL,
    PRIMARY KEY (participant_id, session_id),
    FOREIGN KEY (participant_id) REFERENCES Participant(user_id) ON DELETE CASCADE,
    FOREIGN KEY (session_id) REFERENCES Session(session_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Inventory_Item (
    item_id INT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    quantity_available INT NOT NULL,
    organizer_id INT NOT NULL,
    FOREIGN KEY (organizer_id) REFERENCES Organizer(Organizer_id) ON DELETE RESTRICT,
    CHECK (item_id BETWEEN 100000 AND 999999),
    CHECK (quantity_available >= 0)
) ENGINE=InnoDB;

CREATE TABLE Borrows (
    participant_id INT NOT NULL,
    item_id INT NOT NULL,
    session_id INT NULL,
    quantity INT NOT NULL DEFAULT 1,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    requested_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (participant_id, item_id),
    FOREIGN KEY (participant_id) REFERENCES Participant(user_id) ON DELETE CASCADE,
    FOREIGN KEY (item_id) REFERENCES Inventory_Item(item_id) ON DELETE CASCADE,
    FOREIGN KEY (session_id) REFERENCES Session(session_id) ON DELETE SET NULL,
    CHECK (quantity > 0),
    CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'RETURNED'))
) ENGINE=InnoDB;

CREATE TABLE Expense (
    expense_id INT AUTO_INCREMENT PRIMARY KEY,
    amount DECIMAL(10,2) NOT NULL,
    organizer_id INT NOT NULL,
    FOREIGN KEY (organizer_id) REFERENCES Organizer(Organizer_id) ON DELETE RESTRICT,
    CHECK (amount > 0)
) ENGINE=InnoDB;

CREATE TABLE Sponsor (
    sponsor_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL UNIQUE,
    organizer_id INT NOT NULL,
    FOREIGN KEY (organizer_id) REFERENCES Organizer(Organizer_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE Contribution (
    contribution_id INT AUTO_INCREMENT PRIMARY KEY,
    amount DECIMAL(10,2) NOT NULL,
    sponsor_id INT NOT NULL,
    FOREIGN KEY (sponsor_id) REFERENCES Sponsor(sponsor_id) ON DELETE CASCADE,
    CHECK (amount > 0)
) ENGINE=InnoDB;