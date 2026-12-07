/**
 * Utility functions for Indian College Academic Calendar Classification & Filtering
 * 
 * Rules:
 * Academic Year:
 * - June 2024 to May 2025 is AY "2024-25"
 * - Months 6..12 (June - Dec) -> Year = currentYear, NextYear = currentYear + 1 => "2024-25"
 * - Months 1..5 (Jan - May) -> PrevYear = currentYear - 1, Year = currentYear => "2024-25"
 * 
 * Semester:
 * - Months 6..12 (June - Dec) -> ODD Semester ("Odd Semester (Jun - Dec)")
 * - Months 1..5 (Jan - May) -> EVEN Semester ("Even Semester (Dec - May)")
 */

export const getAcademicYear = (dateInput) => {
  if (!dateInput) return 'N/A';
  const date = new Date(dateInput);
  if (isNaN(date.getTime())) return 'N/A';

  const year = date.getFullYear();
  const month = date.getMonth() + 1; // 1 to 12

  if (month >= 6) {
    const nextYear = (year + 1).toString().slice(-2);
    return `${year}-${nextYear}`;
  } else {
    const prevYear = year - 1;
    const currentYearShort = year.toString().slice(-2);
    return `${prevYear}-${currentYearShort}`;
  }
};

export const getSemester = (dateInput) => {
  if (!dateInput) return 'N/A';
  const date = new Date(dateInput);
  if (isNaN(date.getTime())) return 'N/A';

  const month = date.getMonth() + 1;
  return (month >= 6) ? 'ODD' : 'EVEN';
};

export const getSemesterLabel = (dateInput) => {
  const sem = getSemester(dateInput);
  if (sem === 'ODD') return 'Odd Sem (Jun-Dec)';
  if (sem === 'EVEN') return 'Even Sem (Dec-May)';
  return 'N/A';
};

export const getAcademicYearsList = (requests = []) => {
  const yearsSet = new Set();
  
  // Include current academic year by default
  const currentAY = getAcademicYear(new Date());
  yearsSet.add(currentAY);

  // Extract from existing requests
  requests.forEach(req => {
    if (req.start_date) {
      const ay = getAcademicYear(req.start_date);
      if (ay !== 'N/A') yearsSet.add(ay);
    }
  });

  // Sort chronologically (e.g. 2023-24, 2024-25, 2025-26)
  return Array.from(yearsSet).sort();
};
