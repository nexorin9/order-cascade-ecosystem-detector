#!/usr/bin/env node

import { Command } from 'commander';
import { analyzeCommand } from './commands/analyze';
import { visualizeCommand } from './commands/visualize';

const program = new Command();

program
  .name('order-cascade')
  .description('医嘱级联生态链断裂检测器 CLI')
  .version('1.0.0');

program
  .command('analyze')
  .description('分析医嘱数据，检测级联断裂点')
  .requiredOption('-i, --input <path>', '输入医嘱数据JSON文件路径')
  .option('-o, --output <path>', '输出报告JSON文件路径')
  .option('-f, --format <format>', '输出格式 (json/markdown/html)', 'json')
  .option('--dry-run', '干跑模式，不调用LLM')
  .option('--breakpoint-type <type>', '筛选断裂类型 (no_execution/no_result/no_progression/time_inversion)')
  .option('--patient-id <id>', '筛选患者ID')
  .option('--department <name>', '筛选科室名称')
  .action(analyzeCommand);

program
  .command('visualize')
  .description('生成HTML可视化报告')
  .requiredOption('-i, --input <path>', '输入报告JSON文件路径')
  .option('-o, --output <path>', '输出HTML文件路径')
  .action(visualizeCommand);

program.parse(process.argv);
