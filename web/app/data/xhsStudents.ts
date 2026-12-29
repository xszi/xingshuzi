/** 小红书发布账号（与后端 STUDENTS 一致） */
export type Student = 'a' | 'b' | 'c' | 'd' | 'e' | 'g'

// 展示顺序：考研A / 考研B / 四六级 / 考公A / 考公B / 测试
export const STUDENT_ORDER: Student[] = ['a', 'e', 'b', 'c', 'g', 'd']

// 各分类对应的资料：
//   考研A  → 爽文故事背单词资料
//   考研B  → 思维导图词根词缀背单词资料
//   四六级 → 四六级资料（原四六级A/B 合并，b 保留原有内容）
//   考公A  → 考公行测资料
//   考公B  → 考公申论资料
//   测试   → 测试虚拟资料
export const STUDENT_LABELS: Record<Student, string> = {
  a: '考研A',
  e: '考研B',
  b: '四六级',
  c: '考公A',
  g: '考公B',
  d: '测试'
}

export const studentLabel = (s: string) =>
  STUDENT_LABELS[s as Student] || s

export const STUDENT_TABS = STUDENT_ORDER.map((name) => ({
  name,
  label: STUDENT_LABELS[name]
}))
