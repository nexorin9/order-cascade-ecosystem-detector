import * as fs from 'fs';
import * as path from 'path';
import { runPythonCommand, parseJsonOutput, handleError, checkDependencies } from '../python-subprocess';
import { AnalyzeOptions, AnalysisReport } from '../types';

const SPINNER_CHARS = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠿'];
let spinnerIndex = 0;

function showSpinner(message: string): NodeJS.Timeout {
  return setInterval(() => {
    process.stdout.write(`\r${SPINNER_CHARS[spinnerIndex++ % SPINNER_CHARS.length]} ${message}`);
  }, 100);
}

function stopSpinner(interval: NodeJS.Timeout): void {
  clearInterval(interval);
  process.stdout.write('\r');
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatJson(report: any): string {
  return JSON.stringify(report, null, 2);
}

function formatMarkdown(report: AnalysisReport): string {
  const { total_patients, total_orders, total_cascades, breakpoints_summary, llm_narrative } = report;

  // Calculate complete vs broken cascades
  const cascades_complete = report.cascades.filter(c => c.breakpoints.length === 0).length;
  const cascades_broken = report.cascades.length - cascades_complete;
  const total_breakpoints = breakpoints_summary?.total || 0;

  let md = `# 医嘱级联生态链分析报告\n\n`;
  md += `## 整体概况\n\n`;
  md += `| 指标 | 数值 |\n`;
  md += `|------|------|\n`;
  md += `| 患者数 | ${total_patients} |\n`;
  md += `| 医嘱数 | ${total_orders} |\n`;
  md += `| 级联数 | ${total_cascades} |\n`;
  md += `| 断裂点数 | ${total_breakpoints} |\n`;
  md += `| 完整级联 | ${cascades_complete} |\n`;
  md += `| 断裂级联 | ${cascades_broken} |\n\n`;

  md += `## 断裂类型分布\n\n`;
  md += `| 类型 | 数量 |\n`;
  md += `|------|------|\n`;
  if (breakpoints_summary?.by_type) {
    for (const [type, count] of Object.entries(breakpoints_summary.by_type)) {
      md += `| ${type} | ${count} |\n`;
    }
  }
  md += `\n## 严重程度分布\n\n`;
  md += `| 严重程度 | 数量 |\n`;
  md += `|----------|------|\n`;
  if (breakpoints_summary?.by_severity) {
    for (const [severity, count] of Object.entries(breakpoints_summary.by_severity)) {
      md += `| ${severity} | ${count} |\n`;
    }
  }
  md += `\n`;

  if (llm_narrative) {
    md += `## LLM 叙述报告\n\n${llm_narrative}\n\n`;
  }

  return md;
}

export async function analyzeCommand(options: AnalyzeOptions): Promise<void> {
  const rootDir = path.resolve(__dirname, '../../..');

  // Resolve input/output paths relative to CLI working directory (not rootDir)
  // because user runs command from CLI CWD, not from rootDir
  const resolvedInput = path.isAbsolute(options.input)
    ? options.input
    : path.resolve(process.cwd(), options.input);

  const resolvedOutput = options.output
    ? (path.isAbsolute(options.output)
      ? options.output
      : path.resolve(process.cwd(), options.output))
    : undefined;

  // Validate input file
  if (!fs.existsSync(resolvedInput)) {
    console.error(`Error: Input file not found: ${resolvedInput}`);
    process.exit(1);
  }

  console.log('🔍 医嘱级联生态链断裂检测器');
  console.log('='.repeat(40));

  // Check and install dependencies
  console.log('\n📦 检查Python依赖...');
  await checkDependencies(rootDir);

  // Build Python command args
  const args: string[] = ['-m', 'order_cascade', 'analyze', '--input', resolvedInput];

  // For JSON format, CLI parses stdout and saves to file
  // For other formats (markdown, html), let Python handle output
  if (resolvedOutput && options.format !== 'json') {
    args.push('--output', resolvedOutput);
  }

  args.push('--format', options.format);

  if (options.dryRun) {
    args.push('--dry-run');
  }

  if (options.breakpointType) {
    args.push('--breakpoint-type', options.breakpointType);
  }

  if (options.patientId) {
    args.push('--patient-id', options.patientId);
  }

  if (options.department) {
    args.push('--department', options.department);
  }

  // For markdown/html formats, Python outputs text directly - no JSON parsing needed
  if (options.format !== 'json') {
    console.log('\n🚀 正在执行分析...');
    const result = await runPythonCommand(args, { timeout: 180000 });

    if (!result.success) {
      handleError(result.stderr);
      console.error('\n❌ 分析失败');
      process.exit(1);
    }

    // For markdown/html, Python outputs the complete report directly
    console.log(result.stdout);
    console.log('\n✨ 分析完成!');
    return;
  }

  // For JSON format, parse and display structured output
  console.log('\n🚀 正在执行分析...');
  const result = await runPythonCommand(args, { timeout: 180000 });

  if (!result.success) {
    handleError(result.stderr);
    console.error('\n❌ 分析失败');
    process.exit(1);
  }

  try {
    const report = parseJsonOutput(result.stdout) as AnalysisReport;

    // Save output if specified
    if (resolvedOutput) {
      const outputDir = path.dirname(resolvedOutput);
      if (outputDir && !fs.existsSync(outputDir)) {
        fs.mkdirSync(outputDir, { recursive: true });
      }
      fs.writeFileSync(resolvedOutput, formatJson(report));
      console.log(`\n✅ 报告已保存到: ${resolvedOutput}`);
    }

    // Display results
    const cascades_complete = report.cascades.filter(c => c.breakpoints.length === 0).length;
    const cascades_broken = report.cascades.length - cascades_complete;
    console.log('\n📊 分析结果:');
    console.log('-'.repeat(40));
    console.log(`  患者数: ${report.total_patients}`);
    console.log(`  医嘱数: ${report.total_orders}`);
    console.log(`  级联数: ${report.total_cascades}`);
    console.log(`  断裂点数: ${report.breakpoints_summary?.total || 0}`);
    console.log(`  完整级联: ${cascades_complete}`);
    console.log(`  断裂级联: ${cascades_broken}`);

    if (report.breakpoints_summary) {
      console.log('\n🔴 断裂类型分布:');
      if (report.breakpoints_summary.by_type) {
        for (const [type, count] of Object.entries(report.breakpoints_summary.by_type)) {
          if (count > 0) {
            console.log(`  ${type}: ${count}`);
          }
        }
      }
      console.log('\n⚠️  严重程度分布:');
      if (report.breakpoints_summary.by_severity) {
        for (const [severity, count] of Object.entries(report.breakpoints_summary.by_severity)) {
          if (count > 0) {
            console.log(`  ${severity}: ${count}`);
          }
        }
      }
    }

    if (report.llm_narrative) {
      console.log('\n📝 LLM 叙述报告:');
      console.log('-'.repeat(40));
      console.log(report.llm_narrative);
    }

    if (!options.output) {
      const outputSize = formatBytes(Buffer.byteLength(formatJson(report), 'utf8'));
      console.log(`\n📄 JSON报告大小: ${outputSize}`);
      console.log('(使用 --output 保存完整报告)');
    }

    console.log('\n✨ 分析完成!');
  } catch (err) {
    console.error('\n❌ 解析结果失败:', err);
    console.error('Raw output:', result.stdout.substring(0, 1000));
    process.exit(1);
  }
}
