/** 小红书发布账号（与后端 STUDENTS 一致） */
export type Student = 'a' | 'b' | 'c' | 'd' | 'e' | 'g' | 'h'

// 展示顺序：考研爽文故事 / 考研思维导词 / 四六级 / 考公行测 / 考公申论 / 测试天赋 / 测试城市
export const STUDENT_ORDER: Student[] = ['a', 'e', 'b', 'c', 'g', 'd', 'h']

// 各分类对应的资料：
//   考研爽文故事 → 爽文故事背单词资料
//   考研思维导词 → 思维导图词根词缀背单词资料
//   四六级       → 四六级资料
//   考公行测     → 考公行测资料
//   考公申论     → 考公申论资料
//   测试天赋     → 测试虚拟资料
//   测试城市     → 测试虚拟资料
export const STUDENT_LABELS: Record<Student, string> = {
  a: '考研爽文故事',
  e: '考研思维导词',
  b: '四六级',
  c: '考公行测',
  g: '考公申论',
  d: '测试天赋',
  h: '测试城市'
}

export const studentLabel = (s: string) =>
  STUDENT_LABELS[s as Student] || s

export const STUDENT_TABS = STUDENT_ORDER.map((name) => ({
  name,
  label: STUDENT_LABELS[name]
}))
