
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

const navy = Color(0xFF245B50);
const gold = Color(0xFFE7A6B5);
const bg = Color(0xFFFFF9F5);
const ink = Color(0xFF293B3A);
const mint = Color(0xFFE8F4EF);

String faNumber(Object value) => value.toString().replaceAll('0', '۰').replaceAll('1', '۱').replaceAll('2', '۲').replaceAll('3', '۳').replaceAll('4', '۴').replaceAll('5', '۵').replaceAll('6', '۶').replaceAll('7', '۷').replaceAll('8', '۸').replaceAll('9', '۹');

void main() => runApp(const SabzyarPreview());

class SabzyarPreview extends StatelessWidget {
  const SabzyarPreview({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'سبزیار',
      locale: const Locale('fa', 'IR'),
      supportedLocales: const [Locale('fa', 'IR')],
      localizationsDelegates: const [
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child ?? const SizedBox.shrink()),
      theme: ThemeData(
        useMaterial3: true,
        scaffoldBackgroundColor: bg,
        colorScheme: ColorScheme.fromSeed(seedColor: navy).copyWith(primary: navy, secondary: gold, surface: bg),
        appBarTheme: const AppBarTheme(
          backgroundColor: bg,
          foregroundColor: ink,
          elevation: 0,
          centerTitle: true,
        ),
        cardTheme: CardThemeData(
          color: Colors.white,
          elevation: 1.5,
          shadowColor: Color(0x18245B50),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.all(Radius.circular(22))),
        ),
        navigationBarTheme: NavigationBarThemeData(
          backgroundColor: Colors.white,
          indicatorColor: mint,
          elevation: 8,
          labelTextStyle: WidgetStatePropertyAll(TextStyle(fontWeight: FontWeight.w600, fontSize: 11)),
        ),
        filledButtonTheme: FilledButtonThemeData(
          style: FilledButton.styleFrom(
            backgroundColor: navy,
            foregroundColor: Colors.white,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
            padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
          ),
        ),
      ),
      home: const HomePage(),
    );
  }
}

class DemoQuestion {
  final String text;
  final List<String> options;
  final int answer;
  final String explanation;
  const DemoQuestion(this.text, this.options, this.answer, this.explanation);
}

const demoQuestions = <DemoQuestion>[
  DemoQuestion(
    'در تحلیل سازه‌ها، درجه نامعینی استاتیکی به چه عاملی وابسته است؟',
    ['تعداد درجات آزادی', 'تعداد مجهولات تکیه‌گاهی و داخلی نسبت به معادلات تعادل', 'مدول الاستیسیته', 'طول اعضا'],
    1,
    'درجه نامعینی از مقایسه تعداد مجهولات نیرو با تعداد معادلات مستقل تعادل به دست می‌آید.',
  ),
  DemoQuestion(
    'هدف اصلی رعایت درز انقطاع در ساختمان‌های مجاور چیست؟',
    ['کاهش وزن سازه', 'جلوگیری از برخورد ساختمان‌ها هنگام زلزله', 'افزایش سختی دیافراگم', 'کاهش بار مرده'],
    1,
    'درز انقطاع فاصله‌ای برای کاهش احتمال برخورد ساختمان‌های مجاور در زمان حرکت لرزه‌ای فراهم می‌کند.',
  ),
  DemoQuestion(
    'کدام گزینه نمونه‌ای از بارگذاری ثقلی محسوب می‌شود؟',
    ['بار زلزله', 'بار باد', 'بار مرده', 'نیروی ناشی از تغییر مکان تکیه‌گاه'],
    2,
    'بار مرده از وزن اجزای ثابت ساختمان ناشی می‌شود و در گروه بارهای ثقلی قرار می‌گیرد.',
  ),
];

class DemoExam {
  final String title;
  final String field;
  final String details;
  final IconData icon;
  const DemoExam(this.title, this.field, this.details, this.icon);
}

const exams = <DemoExam>[
  DemoExam('آزمون نمونه عمران', 'عمران', '۳ سؤال نمونه • زمان پیشنهادی ۵ دقیقه', Icons.apartment),
  DemoExam('آزمون نمونه معماری', 'معماری', '۳ سؤال نمونه • زمان پیشنهادی ۵ دقیقه', Icons.architecture),
  DemoExam('آزمون جامع آزمایشی', 'عمران و معماری', '۳ سؤال نمونه • زمان پیشنهادی ۵ دقیقه', Icons.assignment),
];

class HomePage extends StatefulWidget {
  const HomePage({super.key});
  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  int tab = 0;
  int completed = 0;

  void openExam(DemoExam exam) async {
    final score = await Navigator.push<int>(
      context,
      MaterialPageRoute(builder: (_) => QuizPage(title: exam.title)),
    );
    if (score != null && mounted) setState(() => completed++);
  }

  @override
  Widget build(BuildContext context) {
    final pages = [
      _examsPage(),
      _notesPage(),
      _profilePage(),
    ];
    return Directionality(
      textDirection: TextDirection.rtl,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('سبزیار', style: TextStyle(fontWeight: FontWeight.w800)),
          actions: [
            Padding(
              padding: const EdgeInsetsDirectional.only(end: 14),
              child: Center(
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
                  decoration: BoxDecoration(
                    color: gold.withOpacity(.18),
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(color: gold),
                  ),
                  child: const Text('نسخه آزمایشی ۴۷', style: TextStyle(color: Colors.white, fontSize: 11)),
                ),
              ),
            ),
          ],
        ),
        body: pages[tab],
        bottomNavigationBar: NavigationBar(
          selectedIndex: tab,
          onDestinationSelected: (v) => setState(() => tab = v),
          destinations: const [
            NavigationDestination(icon: Icon(Icons.assignment_outlined), selectedIcon: Icon(Icons.assignment), label: 'آزمون‌ها'),
            NavigationDestination(icon: Icon(Icons.menu_book_outlined), selectedIcon: Icon(Icons.menu_book), label: 'جزوه‌ها'),
            NavigationDestination(icon: Icon(Icons.person_outline), selectedIcon: Icon(Icons.person), label: 'حساب من'),
          ],
        ),
      ),
    );
  }

  Widget _hero(String title, String subtitle) => Container(
    width: double.infinity,
    padding: const EdgeInsets.fromLTRB(20, 22, 20, 24),
    decoration: const BoxDecoration(
      color: navy,
      borderRadius: BorderRadius.vertical(bottom: Radius.circular(22)),
    ),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text('آمادگی هوشمند آزمون‌های تخصصی', style: TextStyle(color: gold, fontSize: 12, fontWeight: FontWeight.w700)),
        const SizedBox(height: 9),
        Text(title, style: const TextStyle(color: Colors.white, fontSize: 23, fontWeight: FontWeight.bold)),
        const SizedBox(height: 5),
        Text(subtitle, style: const TextStyle(color: Color(0xFFDCE3EC), height: 1.7)),
      ],
    ),
  );

  Widget _examsPage() => ListView(
    padding: EdgeInsets.zero,
    children: [
      _hero('آزمون‌های سبزیار', 'منابع و آزمون‌های عمران و معماری در یک محیط یکپارچه'),
      Padding(
        padding: const EdgeInsets.fromLTRB(14, 16, 14, 4),
        child: Row(
          children: [
            _stat('۳', 'آزمون نمونه'),
            const SizedBox(width: 9),
            _stat('$completed', 'آزمون انجام‌شده'),
          ],
        ),
      ),
      const Padding(
        padding: EdgeInsets.fromLTRB(16, 14, 16, 8),
        child: Text('آزمون‌های پیشنهادی', style: TextStyle(fontSize: 17, fontWeight: FontWeight.bold, color: navy)),
      ),
      ...exams.map((e) => Card(
        margin: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
        elevation: 1,
        child: ListTile(
          contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
          leading: CircleAvatar(backgroundColor: navy, child: Icon(e.icon, color: gold)),
          title: Text(e.title, style: const TextStyle(fontWeight: FontWeight.bold)),
          subtitle: Padding(
            padding: const EdgeInsets.only(top: 5),
            child: Text('${e.field}  •  ${e.details}'),
          ),
          trailing: const Icon(Icons.chevron_left, color: gold),
          onTap: () => openExam(e),
        ),
      )),
      const Padding(
        padding: EdgeInsets.all(16),
        child: Text('این نسخه برای بررسی ظاهر و جریان اولیه آزمون ساخته شده و اطلاعات آن نمونه و آفلاین است.',
          style: TextStyle(color: Colors.blueGrey, fontSize: 12, height: 1.6)),
      ),
    ],
  );

  Widget _stat(String value, String label) => Expanded(
    child: Container(
      padding: const EdgeInsets.all(13),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(14)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(value, style: const TextStyle(color: navy, fontSize: 22, fontWeight: FontWeight.bold)),
        Text(label, style: const TextStyle(color: Colors.blueGrey, fontSize: 12)),
      ]),
    ),
  );

  Widget _notesPage() => ListView(
    padding: EdgeInsets.zero,
    children: [
      _hero('جزوه‌ها و منابع', 'دسترسی منظم به منابع آموزشی تخصصی'),
      ...[
        ('جزوه نمونه مقررات ملی ساختمان', 'عمران و معماری', Icons.picture_as_pdf),
        ('خلاصه نکات آزمونی سازه', 'عمران', Icons.description),
        ('مرور مبانی طراحی معماری', 'معماری', Icons.menu_book),
      ].map((n) => Card(
        margin: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
        child: ListTile(
          leading: const CircleAvatar(backgroundColor: navy, child: Icon(Icons.picture_as_pdf, color: gold)),
          title: Text(n.$1, style: const TextStyle(fontWeight: FontWeight.bold)),
          subtitle: Text(n.$2),
          trailing: const Icon(Icons.lock_open, color: gold),
          onTap: () => showDialog<void>(
            context: context,
            builder: (_) => AlertDialog(
              title: Text(n.$1),
              content: const Text('این مورد در نسخه نمایشی به‌صورت نمونه نمایش داده شده است. فایل PDF در نسخه متصل به سرور ارائه می‌شود.'),
              actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('متوجه شدم'))],
            ),
          ),
        ),
      )),
    ],
  );

  Widget _profilePage() => ListView(
    padding: EdgeInsets.zero,
    children: [
      _hero('حساب کاربری', 'نمای کلی فعالیت شما در سبزیار'),
      Card(
        margin: const EdgeInsets.all(14),
        child: const ListTile(
          leading: CircleAvatar(backgroundColor: navy, child: Icon(Icons.person, color: gold)),
          title: Text('کاربر آزمایشی', style: TextStyle(fontWeight: FontWeight.bold)),
          subtitle: Text('حساب محلی نسخه نمایشی'),
        ),
      ),
      Card(
        margin: const EdgeInsets.symmetric(horizontal: 14),
        child: ListTile(
          leading: const Icon(Icons.fact_check_outlined, color: gold),
          title: const Text('آزمون‌های انجام‌شده'),
          trailing: Text(faNumber(completed), style: const TextStyle(fontWeight: FontWeight.bold, color: navy)),
        ),
      ),
      const Padding(
        padding: EdgeInsets.all(16),
        child: Text('ورود پیامکی، خرید آنلاین و همگام‌سازی اطلاعات در این نسخه فعال نیست.',
          style: TextStyle(color: Colors.blueGrey, height: 1.7)),
      ),
    ],
  );
}

class QuizPage extends StatefulWidget {
  final String title;
  const QuizPage({super.key, required this.title});
  @override
  State<QuizPage> createState() => _QuizPageState();
}

class _QuizPageState extends State<QuizPage> {
  int index = 0;
  final Map<int, int> answers = {};

  Future<void> finish() async {
    final score = List.generate(demoQuestions.length, (i) => answers[i] == demoQuestions[i].answer ? 1 : 0)
        .fold<int>(0, (a, b) => a + b);
    await showDialog<void>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('نتیجه آزمون'),
        content: Text('پاسخ صحیح: ${faNumber(score)} از ${faNumber(demoQuestions.length)}\nدرصد پاسخ صحیح: ${faNumber((score * 100 / demoQuestions.length).round())}٪'),
        actions: [TextButton(onPressed: () => Navigator.pop(dialogContext), child: const Text('بستن'))],
      ),
    );
    if (mounted) Navigator.pop(context, score);
  }

  @override
  Widget build(BuildContext context) {
    final q = demoQuestions[index];
    return Directionality(
      textDirection: TextDirection.rtl,
      child: Scaffold(
        appBar: AppBar(title: Text(widget.title)),
        body: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                Text('سؤال ${faNumber(index + 1)} از ${faNumber(demoQuestions.length)}', style: const TextStyle(fontWeight: FontWeight.bold)),
                Text(faNumber('${((index + 1) * 100 / demoQuestions.length).round()}') + '٪', style: const TextStyle(color: navy)),
              ]),
              const SizedBox(height: 9),
              LinearProgressIndicator(value: (index + 1) / demoQuestions.length, color: gold, backgroundColor: Colors.black12),
              const SizedBox(height: 24),
              Text(q.text, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold, height: 1.7)),
              const SizedBox(height: 16),
              ...List.generate(q.options.length, (i) => Card(
                child: RadioListTile<int>(
                  value: i,
                  groupValue: answers[index],
                  activeColor: gold,
                  title: Text(q.options[i]),
                  onChanged: (v) => setState(() => answers[index] = v!),
                ),
              )),
              const Spacer(),
              Row(children: [
                if (index > 0)
                  OutlinedButton(onPressed: () => setState(() => index--), child: const Text('سؤال قبل')),
                const Spacer(),
                FilledButton(
                  style: FilledButton.styleFrom(backgroundColor: navy),
                  onPressed: () {
                    if (index < demoQuestions.length - 1) {
                      setState(() => index++);
                    } else {
                      finish();
                    }
                  },
                  child: Text(index < demoQuestions.length - 1 ? 'سؤال بعد' : 'ثبت و مشاهده نتیجه'),
                ),
              ]),
            ],
          ),
        ),
      ),
    );
  }
}
